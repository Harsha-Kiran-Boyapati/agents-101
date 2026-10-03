# Lesson 5: Models and providers

## The idea

Three words get mixed up:

- A **model** is the LLM itself: a particular set of weights, such as one of the Claude, GPT or Gemini models. The company that trained it is its owner.
- A **provider**, also called an **inference provider**, is the company that runs a model on its servers and lets you send requests to it. Producing output from a model is called **inference**.
- A **router** is a service that sits in front of many providers. You have one account, one API key and one API, and the router sends each request to a provider that runs the model you asked for. OpenRouter, which you set up in Lesson 0, is a router.

The provider is not always the owner. Anthropic trains Claude and runs it in its own API, and Claude is also run by Amazon (on Amazon Bedrock) and by Google (on Vertex AI). The same model can have a different price, speed and availability on each provider.

## Closed and open-weight models

A **closed** model is one whose weights its owner keeps private. Only the owner, and providers the owner has agreed to, can run it. Claude is closed: you reach it through Anthropic, Amazon Bedrock or Google Vertex AI.

An **open-weight** model is one whose weights are published (Lesson 1). Anyone with enough GPUs can run it, so many providers can offer the same model, each at its own price and speed. DeepSeek models are an example.

## Model names

On OpenRouter, a model is named `provider/model-name`, for example `anthropic/claude-opus-5` or `deepseek/deepseek-v4-flash`. You put this name in your request to choose the model.

Some names end with a variant after a colon. `:free` is a free version of a model, with limits (see below).

Use the full name, with its version. Providers release new versions often and retire old ones, so a model you used last month may be gone. When your results change, check whether the model changed.

## How models differ

Models differ in the things you will check when you choose one:

| What | What to look at |
|---|---|
| Price | Dollars per million input tokens and per million output tokens (Lesson 2). Across models this runs from a few cents to tens of dollars. |
| Context window | How many tokens fit in one request (Lesson 3). |
| Reasoning | Whether the model can think before answering, and whether you can turn it off (Lesson 4). |
| Inputs | Text only, or also images, audio, video and files (Lesson 1). |
| Tool calling | Whether it can call tools. Agents need this from Lesson 12 onward. |
| Speed | How fast it generates tokens. Smaller models are usually faster. |

A larger, more capable model usually costs more and is slower (Lesson 1).

## Find a model on OpenRouter

Go to [openrouter.ai/models](https://openrouter.ai/models). The page lists models with their price and context window, and each model has its own page with more detail. For each model you can see which request settings it supports. Look for `tools` (tool calling) and `reasoning`.

OpenRouter also publishes the same information as data. Open [openrouter.ai/api/v1/models](https://openrouter.ai/api/v1/models) in your browser to see it. For each model it lists the price, the context window and the supported settings.

## Free models

Some models are free: their input and output price is 0. Many have a name ending in `:free`.

Free models are fine for learning, but they have limits on how many requests you can send, and they change or disappear more often than paid ones. If you cannot pay for credit, use a free model that supports tools, and expect to hit the limit sometimes.

## Choosing a model

Start with a capable model, so you can see what is possible. If it works, try a cheaper one on the same task and compare. Part 6 shows how to measure whether the cheaper model is good enough.

## The model this course uses

The lessons use `deepseek/deepseek-v4.1-flash`, DeepSeek's V4.1 Flash. At the time of writing:

- It has a 1M-token window.
- It accepts text and images.
- It supports tool calling.
- It thinks by default. You can choose the effort (`low`, `high` or `max`) or turn thinking off (Lesson 4).
- It answers short questions in a few seconds.

It is an open-weight model, so many providers run it, DeepSeek among them, and their prices differ. The listed price is $0.30 per million input tokens and $1.20 per million output tokens, which is what most providers charge. The cheapest charge about 2 cents for input, and the most expensive about 45 cents for input and $1.80 for output. The provider that serves your request sets what you pay. Each short request in these lessons costs a few hundredths of a cent.

The model name is stored in your `.env` file, next to your API key:

```
OPENROUTER_MODEL=deepseek/deepseek-v4.1-flash
```

The programs in this course read the model name from `OPENROUTER_MODEL`. To try another model, change that one line and nothing else. Use a model that supports tool calling. Other models may offer different effort levels or reject some settings, so check the model's page. Outputs will also differ from the ones in the lessons, because different models write differently, and because outputs vary from run to run (Lesson 1).

---

Next: [Lesson 6: Your first request](06-your-first-request.md)
