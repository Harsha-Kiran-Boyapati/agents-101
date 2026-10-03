# Lesson 0: Set up your project

Create the project folder and get an API key. No code yet; that starts in the next lessons.

This course uses Python. If you have never written Python, start with Python 101 first.

You need a terminal, VS Code and uv. Check uv:

```bash
uv --version
```

If you see "not found", close the terminal, open a new one and try again. If that fails, install uv from [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) and install VS Code from [code.visualstudio.com](https://code.visualstudio.com).

## Step 1: Make your project folder

In the terminal, run these lines one at a time:

```bash
uv init --bare agents-101
cd agents-101
uv add notebook requests python-dotenv
code .
```

- `uv init --bare agents-101` makes a new folder called `agents-101`.
- `cd agents-101` moves you into it.
- `uv add notebook requests python-dotenv` installs three packages: Jupyter Notebook, `requests` for sending HTTP requests, and `python-dotenv` for reading your API key from a file.
- `code .` opens the folder in VS Code.

If `code .` is not found, open VS Code yourself and choose **File → Open Folder**, then pick `agents-101`.

In VS Code's file list, click **New Folder** and name it `src`. Your notebooks and programs go there.

## Step 2: Get an API key

An **API key** is a long string of characters that identifies your account when your program sends requests to a service. You pay for what your requests use, and the key is how the service knows whom to charge.

You will use [OpenRouter](https://openrouter.ai). One OpenRouter key works with models from many companies, so you can switch models without making a new account each time.

1. Go to [openrouter.ai](https://openrouter.ai) and sign up.
2. Open [openrouter.ai/settings/credits](https://openrouter.ai/settings/credits) and add a few dollars of credit. That is enough for this whole course.
3. Open [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys) and create a key. Name it `agents-101`.
4. Copy the key now. OpenRouter shows it once.

Some OpenRouter models are free, with limits on how many requests you can send. Lesson 5 covers how to choose a model.

## Step 3: Save the key and the model in a file

In VS Code, create a new file in the `agents-101` folder (not inside `src`) and name it `.env`. The name starts with a dot.

Put these two lines in it, with your key in place of `paste-your-key-here`:

```
OPENROUTER_API_KEY=paste-your-key-here
OPENROUTER_MODEL=meta/muse-spark-1.3-contributor
```

The first line is your key. The second line is the name of the model the course programs use. Lesson 5 explains model names, and you can change this line later to try another model.

No spaces around the `=`, and no quotes. Save the file.

Treat the key like a password:

- Do not paste it into a notebook or a `.py` file.
- Do not share it, post it or put it in a screenshot.
- If it leaks, anyone can spend your credit. Delete it on the OpenRouter keys page and make a new one.

## Check

The file list in VS Code should show this at the top level of `agents-101`:

```
.env
pyproject.toml
src
```

`uv` also creates a `uv.lock` file and a `.venv` folder when it installs the packages; they may appear in the list.

You will use the key for the first time in Lesson 6.

## Stuck?

**`uv` is not found.**
Close the terminal, open a new one and type `uv --version` again.

**`code .` is not found.**
Open VS Code yourself and use **File → Open Folder**.

**`.env` is not in the file list.**
Check that you created it in `agents-101`, not in `src`, and that the name is exactly `.env`, with the dot at the start and nothing after `env`.

**I did not copy the key.**
Go back to the keys page, delete that key and create a new one.

**OpenRouter will not take my payment.**
Use one of the free models. Lesson 5 shows how to find them.

---

Next: [Lesson 1: LLM introduction](01-llm-introduction.md)
