# Lesson 1: LLM introduction

## The idea

LLM stands for **large language model**. It is a program that takes text in and produces text out. Under the hood it does one thing: given the text so far, it predicts what comes next, one piece at a time. Lesson 2 covers what those pieces are.

Examples of LLMs:

- the GPT series from OpenAI
- the Claude series from Anthropic
- the Gemini series from Google
- DeepSeek from DeepSeek

Every agent you build in this course is an LLM plus code around it.

## Where LLMs fit

LLMs sit at the end of a chain of narrowing fields:

- **Machine learning** is the field of programs that learn from data instead of following rules someone wrote by hand.
- **Deep learning** is a part of machine learning that uses neural networks with many layers.
- A **neural network** is a program made of layers of numbers that are adjusted during training until its outputs are good.
- A **transformer** is one design for a neural network.

All the LLMs we use in this course are built as transformers.

## Where transformers came from

The transformer design was published in 2017. Most people first met it through ChatGPT, which was released at the end of 2022.

Before that, each kind of data had its own specialised design: one for language, another for images, another for video, another for audio. The transformer worked so well for language that it is now used for those other kinds of data too.

## Multimodal models

A model that works with more than one kind of data is **multimodal**. A *modality* is a kind of data: text, images, audio, video.

- **Input**: many current models accept images along with text, so you can send a photo or a screenshot and ask about it. Some also accept PDFs, audio or video.
- **Output**: most models you chat with produce text. Some can also produce images or speech.
- **Not all models**: a model can be text-only. Which modalities it supports depends on the model, so check before you send an image to a model that cannot read it.

In this course we work almost entirely with text in and text out.

## How an LLM is made

An LLM is trained on a very large amount of text, most of it from the internet. Training means showing the model text and adjusting its numbers until it gets good at predicting what comes next. Because of this, it handles language well: it can answer questions, summarise, translate and write code.

## Generation is sequential

An LLM writes its answer one **token** at a time. A token is a piece of text, usually a word or part of a word; Lesson 2 covers them. To produce a reply, the model:

1. reads all the text so far
2. predicts the next token
3. adds that token to the text
4. goes back to step 1 with the longer text

It stops when it predicts a special token that means "end", or when it reaches a length limit.

A token the model has produced is never changed. It cannot go back and revise, and everything it has written so far is part of what it reads when it picks the next token.

## An LLM is software

An LLM is not magic. It is software that runs on GPUs. It needs two files:

- a **program** file, the code that runs the model
- a **weights** file, the numbers the model learned in training

The weights file is the large one. The providers (OpenAI, Anthropic, Google and others) run the model on their own GPUs, so you do not download anything.

## How you use an LLM

You reach an LLM through an **HTTP API**. Your program sends an HTTP request containing your text to the provider's server. The server runs the model and sends back a response containing the text the model generated.

LLMs are **stateless**. The model keeps nothing between requests: each request is handled as if the model had never seen you. A chat app seems to remember the conversation because it sends the whole conversation again with every new message.

So everything the model needs to know has to be in the request. Lesson 3 covers how much a request can hold, and Lesson 7 covers how a conversation is put into one.

## The output varies

An LLM picks each next piece from a set of likely candidates, so the same input can give different outputs on different runs. Keep that in mind for the rest of the course: when you test an agent, one run does not tell you much.

## How models differ

Different LLMs differ in:

- **capabilities**: what they can do well, and how well
- **cost**: what you pay for each request
- **latency**: how long you wait for the answer

A bigger, more capable model is usually slower and costs more. Lesson 5 covers choosing between them.

## Watch

Andrej Karpathy's talk [Intro to Large Language Models](https://www.youtube.com/watch?v=zjkBMFhNj_g) is a one-hour introduction to what an LLM is, how it is trained and how it is used. It covers the same ground as this lesson in more depth.

---

Next: [Lesson 2: Tokens](02-tokens.md)
