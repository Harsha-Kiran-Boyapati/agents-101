sandboxes provide boundaries for tool calls.
for example giving unbounded access to your laptop to the agent via bash tool is reckless as it can do something it is not allowed to do like delete things, exfiltrate your data outside, add some malicious software etc. So you try to provide restrictions on what the sandbox can do
sandboxes can isolate data between cross user workloads/sessions
using one sandbox per session is one approach used by for example claude managed agents, also used by vibe coding platform like lovable.
