# Lesson 2: Tokens

## The idea

An LLM works with **tokens**. Tokens go in, and tokens come out. Model generates its output sequentially one token at a time.

## Text to tokens and back

The model never sees text directly. A program called **encoder** converts the input into a sequence of tokens before the model reads it, and a second program called **decoder** converts the model's output tokens back into something you can read.

## What a token is

A token is an integer. The model has a fixed **vocabulary**, a list in which each integer stands for one piece of text: a whole word, part of a word, a punctuation mark or a space. Common words are usually one token. Rare words are split into several tokens.

So the model reads and writes sequences of integers. The encoder and decoder translate between those integers and text.

## See tokens yourself

OpenAI has a tokenizer page: [platform.openai.com/tokenizer](https://platform.openai.com/tokenizer). Type some text and it shows how the text is split into tokens, and the token ids.

1. Type an English sentence, such as `Hello, how are you?`.
2. Type the same sentence in Hindi: `आप कैसे हैं?`.
3. Type it in Telugu: `మీరు ఎలా ఉన్నారు?`.

Compare the number of tokens with the number of characters. In English, a token holds more characters, roughly four on average. In Indian languages, a token holds fewer characters, so the same sentence takes more tokens.

Different models use different tokenizers, so the same text can give a different count on a different model. This page shows OpenAI's tokenizer, which is a close guide for other models but not exact.

## Tokens set the price

LLM pricing is quoted in US dollars per million **input** tokens and per million **output** tokens, and the two prices are different. Output costs more.

For example, a Claude Opus model costs $5 per million input tokens and $25 per million output tokens. Prices change, so check the provider's pricing page for current numbers.

Because Indian languages take more tokens for the same text, the same message costs more in Telugu than in English.

## Tokens set the context window

The **context window** is the number of tokens a model can handle in one request. Input and output are counted together. Context windows are quoted in tokens, for example 128K, 200K or 1M. Most models do not go past about 1M tokens.

Lesson 3 covers context windows.

---

Next: [Lesson 3: Context windows](03-context-windows.md)
