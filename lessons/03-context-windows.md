# Lesson 3: Context windows

## The idea

The **context window** is the number of tokens a model can handle in one request. Input and output are counted together, so a model with a 200K window can take 150K tokens in and write up to 50K tokens out, but not more than 200K in total.

The model is stateless (Lesson 1), so everything it needs to know has to be inside the window for that request. Nothing outside it exists for the model.

## What goes into the window

Everything you send, and everything the model writes in reply:

- the system prompt
- every earlier message, from you and from the model
- the definitions of any tools the model can call
- the results of any tool calls
- the model's reply, including any tokens it spends thinking before answering

Tool results are easy to forget. When an agent runs a command that prints a long file or a long log, all of that output becomes tokens in the window.

## A conversation grows every turn

Because the model keeps nothing between requests, each new request has to carry the whole conversation so far. Say each message you send is 100 tokens and each reply is 300 tokens:

| Request | What it carries | Input tokens |
|---|---|---|
| 1 | your first message | 100 |
| 2 | message 1, reply 1, your second message | 500 |
| 3 | messages 1 and 2, replies 1 and 2, your third message | 900 |

The input grows by a few hundred tokens every turn, and the window fills up whether or not the conversation changes topic.

## How big windows are

Current models have windows from about 128K tokens up to 1M. In English, a token is roughly three quarters of a word, which makes:

| Window | Roughly |
|---|---|
| 128K tokens | 96,000 words |
| 200K tokens | 150,000 words |
| 1M tokens | 750,000 words |

Indian languages use more tokens for the same text, so fewer words fit.

## Output has its own limit

Separate from the window, a model has a maximum number of tokens it will generate in one reply. This is usually well below the window size. You can also ask for a lower limit in your request. A reply that hits the limit stops mid-sentence.

## When you go over

If the input is larger than the window, the provider usually rejects the request with an error. Behaviour differs between providers, so check the docs for the one you use.

## A bigger window is not free

A request that carries more tokens costs more, because input tokens are priced (Lesson 2), and a long conversation is billed in full on every request. Long requests also take longer to process. Models also tend to use very long inputs less reliably than short ones, so an agent that keeps everything in the window can perform worse than one that keeps only what it needs.

Deciding what to keep in the window and what to drop is a large part of building agents.

---

Next: [Lesson 4: Reasoning and effort](04-reasoning-and-effort.md)
