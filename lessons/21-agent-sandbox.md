a sandbox sets bounds on what an agent's tool calls can do, and on what running the code the agent wrote can do.
for example giving unbounded access to your laptop to the agent via bash tool is reckless as it can do something it is not allowed to do like delete things, exfiltrate your data outside, add some malicious software etc. So you try to provide restrictions on what the sandbox can do
sandboxes can isolate data between cross user workloads/sessions
using one sandbox per session is one approach used by for example claude managed agents, also used by vibe coding platform like lovable.

---

# Outline (to revisit)

Likely shape: talk through a hypothetical k8s sandbox, improve it step by step, then use a sandbox provider that already does all of it. Nothing below is run yet.

## The idea

- Why bash needs a boundary and file tools did not (`safe_path` can check a path; it cannot check a shell command).
- What a sandbox restricts: files, network, secrets, time and resources.
- One sandbox per session.

## A naive sandbox on k8s (hypothetical)

- One pod per session; the tools run inside it.
- Snapshot the workspace to an object store every N seconds.
- Before stopping an idle pod, snapshot it, so an idle sandbox does not keep costing money. A later turn in the same session restores from the snapshot.
- No network isolation and no secret protection yet. Say so.

## Improving it

- **Persist the filesystem before stopping:** snapshot on idle, restore on the next turn.
- **Keep secrets away from the model:** the model can run `env`, so never put keys in the sandbox's environment. Keep them outside and add them to outgoing requests in a proxy or the tool layer.
- **Network policies:** default deny, with an allowlist of hosts.
- **Isolate two sandboxes:** separate pods, namespaces and service accounts; a shared kernel versus a microVM.

## Use a provider

- The list above is real work, which is why there are so many sandbox provider companies. Search for the current list before naming any.
- Pick one provider that covers the list (persistence, secrets, network policy, isolation) and run the agent against it.

## Open decisions

- Which provider to run (E2B was used in cs329z).
- Whether to run the k8s part (`kind` plus MinIO) or only talk through it.
