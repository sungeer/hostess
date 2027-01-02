# hostess

A minimal agent for your terminal: discuss design plans, read and write design documents, and look up information online.

## Install

```bash
python -m pip install python-dotenv requests
```

## Config

Create a `.env` in the project root:

```bash
LLM_BASE_URL=https://api.xiaomimimo.com/v1
LLM_KEY=sk-xxx
LLM_MODEL=mimo-v2.6-pro
BASH_PATH=C:\Apps\Git\bin\bash.exe
```

## Running

Start from the directory you want to work in (it becomes the workspace):

```bash
python run.py
```

## Tools

`read_file` `write_file` `apply_patch` `list_dir` `find_files` `grep` `web_search` `web_fetch` `clock` `bash`

- Read tools can access outside the workspace; write tools are locked to it
- `web_fetch` has SSRF protection
- `bash` runs git bash (`BASH_PATH`); timeout kills the whole process tree via Job Object
- Ctrl+C interrupts the current reply, `/exit` quits, `/clear` clears history
