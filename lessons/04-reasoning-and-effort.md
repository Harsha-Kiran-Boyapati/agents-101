# Lesson 4: Reasoning and effort

## The idea

Many models can **reason**: they write out their thinking before they write the answer. The thinking is ordinary text, generated one token at a time like everything else (Lesson 1), and it comes first. The answer follows.

This helps because the model reads everything it has written so far when it picks the next token. Working through a problem step by step gives it intermediate results to build on, instead of having to jump straight to the answer.

Reasoning is a capability of a model, not a separate kind of model:

- Some models always reason.
- Some can reason, and you choose per request whether they do.
- Some do not reason and answer straight away.

Which one a model is depends on the model. Lesson 5 covers where to look it up.

## Thinking tokens

The tokens a model spends thinking are called **thinking tokens** or **reasoning tokens**. They behave like other output tokens:

- You pay for them at the **output** price (Lesson 2).
- They count toward the output limit and the context window (Lesson 3).
- They take time to generate, so a reply that starts with a long think arrives later.

Whether you can read the thinking depends on the provider. Some return it in full, some return a summary, and some do not return it at all. You are charged for the tokens either way.

## Effort

**Effort** is a setting that controls how much a model thinks before it answers. Typical levels are low, medium and high, and some providers offer more levels above and below those.

| Effort | What you get |
|---|---|
| Lower | Faster and cheaper. Enough for simple tasks. |
| Higher | Slower and more expensive. Better on hard problems. |

A simple task, such as reformatting text or looking something up, gains little from a long think. A multi-step problem, such as debugging code or working through a calculation, gains a lot. For models that allow it, you can also turn thinking off.

Effort only applies to models that can reason. On a model that cannot, the setting is ignored or the provider rejects the request, depending on the provider.

Effort is the setting you will change most often, because it trades answer quality against cost and delay.

## Setting effort

The name and the allowed values differ between providers, so check the docs of the one you use. For example:

- OpenAI calls it `reasoning_effort`.
- OpenRouter takes a `reasoning` object in the request. Its `effort` field accepts levels from `minimal` up to `high` and beyond, and `none` turns thinking off. Instead of a level, you can give a `max_tokens` budget for the thinking.

Lesson 8 shows where these go in a request.

## Thinking can use up the output limit

Thinking tokens count toward the maximum number of tokens the model may generate (Lesson 3). If the model spends all of that limit thinking, the reply comes back with no answer in it, and you are still charged for the tokens it used.

If a reply is empty, or stops early, raise the output limit or lower the effort.

## Other settings

Models that reason often restrict other settings, such as temperature. Lesson 8 covers them.

---

Next: [Lesson 5: Models and providers](05-models-and-providers.md)
