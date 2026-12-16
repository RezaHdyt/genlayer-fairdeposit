// Deploy FairDeposit to Studionet and exercise the full lifecycle.
// Uses the agent wallet in ~/.genlayer/wallet.json (never printed).
// A throwaway tenant account is generated and funded with test GEN only.
import fs from "fs";
import { createClient, createAccount, generatePrivateKey } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

const GEN = 10n ** 18n;
const wallet = JSON.parse(
  fs.readFileSync(process.env.HOME + "/.genlayer/wallet.json", "utf8")
);
const landlord = createAccount(wallet.privateKey);
const tenantKey = generatePrivateKey();
const tenant = createAccount(tenantKey);

const clientFor = (account) => createClient({ chain: studionet, account });
const landlordClient = clientFor(landlord);
const tenantClient = clientFor(tenant);

const evidence = { network: "studionet", chainId: 61999, txs: {} };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function write(client, address, functionName, args, value = 0n, label) {
  let fees;
  try {
    const est = await client.estimateTransactionFeesForWrite({
      address,
      functionName,
      args,
      value,
    });
    fees = { distribution: est.distribution, feeValue: est.feeValue };
    console.log(label, "feeValue", String(est.feeValue));
  } catch (e) {
    console.log(label, "fee estimate failed, sending without:", e.message?.slice(0, 160));
  }
  const hash = await client.writeContract({ address, functionName, args, value, fees });
  console.log(label, "tx", hash);
  evidence.txs[label] = hash;
  fs.writeFileSync(new URL("./deployment-v3.json", import.meta.url), JSON.stringify(evidence, null, 2));
  let receipt;
  for (let attempt = 1; ; attempt++) {
    try {
      receipt = await client.waitForTransactionReceipt({
        hash, waitUntil: "decided", interval: 5000, retries: 60,
      });
      break;
    } catch (e) {
      if (attempt >= 6) throw e;
      console.log(label, "receipt wait retry", attempt, String(e.message||e).slice(0,120));
      await sleep(10000);
    }
  }
  console.log(label, "status", receipt.statusName || receipt.status);
  return receipt;
}

console.log("landlord", landlord.address);
console.log("tenant", tenant.address);
console.log(
  "landlord balance",
  (await landlordClient.getBalance({ address: landlord.address })).toString()
);

// Fund tenant with 0.3 test GEN for the deposit + fees.
const fundHash = await landlordClient.sendTransaction({ to: tenant.address, value: (3n * GEN) / 10n });
console.log("fund tenant tx", fundHash);
evidence.txs.fund_tenant = fundHash;
await sleep(5000);
console.log(
  "tenant balance",
  (await tenantClient.getBalance({ address: tenant.address })).toString()
);

// Deploy
const code = fs.readFileSync(new URL("../contracts/fair_deposit.py", import.meta.url), "utf8");
let deployFees;
try {
  const est = await landlordClient.estimateTransactionFees();
  deployFees = { distribution: est.distribution, feeValue: est.feeValue };
  console.log("deploy feeValue", String(est.feeValue));
} catch (e) {
  console.log("deploy fee estimate failed, sending without:", e.message?.slice(0, 160));
}
const deployHash = await landlordClient.deployContract({ code, args: [], fees: deployFees });
console.log("deploy tx", deployHash);
evidence.txs.deploy = deployHash;
let deployReceipt;
for (let attempt = 1; ; attempt++) {
  try {
    deployReceipt = await landlordClient.waitForTransactionReceipt({
      hash: deployHash, waitUntil: "decided", interval: 5000, retries: 60,
    });
    break;
  } catch (e) {
    if (attempt >= 6) throw e;
    console.log("deploy receipt retry", attempt, String(e.message||e).slice(0,120));
    await sleep(10000);
  }
}
console.log("deploy status", deployReceipt.statusName || deployReceipt.status);
const contractAddress =
  deployReceipt.contractAddress ||
  deployReceipt.recipient ||
  deployReceipt.data?.contract_address;
console.log("contract", contractAddress);
evidence.contract = contractAddress;
if (!contractAddress) {
  console.log("receipt keys", Object.keys(deployReceipt));
  fs.writeFileSync(new URL("./deployment-v3.json", import.meta.url), JSON.stringify(evidence, null, 2));
  process.exit(1);
}

// Lifecycle: bond 0.05 GEN, deposit 0.2 GEN
await write(
  landlordClient,
  contractAddress,
  "create_agreement",
  [
    tenant.address,
    "Security deposit covers documented damage beyond fair wear and tear, unpaid rent, and cleaning if the unit is left unclean. Move-in and move-out inspection reports are the evidence of record.",
    (2n * GEN) / 10n,
    120n, // response window seconds (demo; default 0 = 7 days)
  ],
  GEN / 20n,
  "create_agreement"
);
await write(tenantClient, contractAddress, "fund_deposit", ["fd-1"], (2n * GEN) / 10n, "fund_deposit");
await write(
  landlordClient,
  contractAddress,
  "open_claim",
  ["fd-1", "https://example.com/", 6000n],
  0n,
  "open_claim"
);
// RESPONDED path (equivalence-fix exercise): tenant responds before deadline,
// then resolve_claim must enforce validator bps tolerance.
await write(
  tenantClient,
  contractAddress,
  "respond_claim",
  ["fd-1", "https://example.org/"],
  0n,
  "respond_claim"
);
await write(landlordClient, contractAddress, "resolve_claim", ["fd-1"], 0n, "resolve_claim_responded");

const agreement = await landlordClient.readContract({
  address: contractAddress,
  functionName: "get_agreement",
  args: ["fd-1"],
});
console.log("agreement", JSON.stringify(agreement, (k, v) => (typeof v === "bigint" ? v.toString() : v), 2));
evidence.agreement = JSON.parse(
  JSON.stringify(agreement, (k, v) => (typeof v === "bigint" ? v.toString() : v))
);
evidence.landlord = landlord.address;
evidence.tenant = tenant.address;
fs.writeFileSync(new URL("./deployment-v3.json", import.meta.url), JSON.stringify(evidence, null, 2));
console.log("saved deploy/deployment-v3.json");
