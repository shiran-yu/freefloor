"""Send a Freefloor round to a local Bittensor chain and read the weights back.

Needs `pip install bittensor` and a local chain with fast blocks. We ran the program /target/fast-runtime/release/node-subtensor
from the official image ghcr.io/opentensor/subtensor-localnet (pulled 23 December 2026) directly, not through Docker, as one node of about 0.7 GB:

    node-subtensor --chain dev --one --validator --force-authoring --base-path /tmp/dev --rpc-port 9944 \\
        --unsafe-force-node-key-generation

Wait until its log says "Imported #1", then run this file; it takes about a minute. It uses the public development keys (//Alice and so on)
and never opens a wallet file. The address is fixed on purpose: do not point it at a real network.
"""
import sys, time, types
import bittensor as bt
from bittensor.sp_core import Keypair
from freefloor.core import pay


def dev(name):
    key = Keypair.create_from_uri("//" + name)
    return types.SimpleNamespace(name=name, coldkey=key, coldkeypub=key, hotkey=Keypair.create_from_uri(f"//{name}//hot"))


def do(chain, who, intent, tries=8):
    for _ in range(tries):
        r = chain.execute(intent, who, shielded=False)   # a one-node chain has no shield
        if r.success or not any(x in r.message for x in ("protected weights window", "too fast", "too soon")):
            break
        chain.wait_for_block(chain.block + 7)   # the chain asks us to wait
    print(f"{type(intent).__name__:17} {who.name:8} {'ok' if r.success else 'FAILED'}  {r.message}")
    if not r.success:
        sys.exit(1)
    return r


with bt.SyncClient("ws://127.0.0.1:9944") as chain:
    get = lambda item, *key: chain.query(("SubtensorModule", item), list(key))
    owner, miners = dev("Alice"), [dev("Bob"), dev("Charlie"), dev("Dave")]
    hot = owner.hotkey.ss58_address
    made = do(chain, owner, bt.RegisterSubnet(hotkey_ss58=hot))
    net = next(e["attributes"][0] for e in made.events if e["event_id"] == "NetworkAdded")
    do(chain, owner, bt.SetHyperparameter(net, "network_pow_registration_allowed", True))   # paid registration needs the MEV shield, which one node lacks
    for m in miners:
        do(chain, m, chain.mine_pow_registration(net, m.hotkey.ss58_address, m.coldkey.ss58_address, workers=2, backend="cpu"))
    chain.wait_for_block(chain.block + 20)
    do(chain, owner, bt.StartCall(net))
    do(chain, owner, bt.AddStake(hot, net, 1000, slippage_protection=False))
    uid = {m.name: get("Uids", net, m.hotkey.ss58_address) for m in miners}
    print("subnet", net, "miners", uid)

    # Bob wins a task no free tool finishes, Charlie beats the floor of another, Dave resells the free tool.
    sent = pay(dict(owner_uid=get("Uids", net, hot), min_gain=0.03, tasks=[
        dict(task="board-1", size=120, floor=None, entries=[dict(uid=uid["Bob"], ok=True, value=852)]),
        dict(task="board-2", size=64, floor=410, entries=[dict(uid=uid["Bob"], ok=True, value=408), dict(uid=uid["Charlie"], ok=True, value=371)]),
        dict(task="board-3", size=200, floor=990, entries=[dict(uid=uid["Dave"], ok=True, value=990)])]))
    print("freefloor", sent)
    do(chain, owner, bt.SetWeights(net, sent["uids"], sent["weights"]))
    for _ in range(60):   # commit-reveal: the chain shows the weights after the reveal round
        stored = dict(get("Weights", net, get("Uids", net, hot)) or [])
        if stored:
            break
        time.sleep(1)
    print("on chain ", stored)
    total = sum(stored.values()) or 1
    good = set(stored) == set(sent["uids"]) and all(abs(stored[u] / total - w / 65535) < 1e-4 for u, w in zip(sent["uids"], sent["weights"]))
    print("MATCH: the chain holds the shares that Freefloor computed" if good else "MISMATCH")
    sys.exit(not good)
