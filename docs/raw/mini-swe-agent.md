## The minimal AI software engineering agent

📣 [mini-swe-agent now powers Ramp SWE-Bench](https://labs.ramp.com/swebench)  
📣 [mini-swe-agent beats Claude Code and Codex on DeepSWE](https://deepswe.datacurve.ai/blog#evaluation-harness)  
📣 [Run mini-swe-agent on our new & extremely challenging benchmark, ProgramBench](https://mini-swe-agent.com/latest/usage/programbench/)  
📣 [New tutorial on building minimal AI agents](https://minimal-agent.com/)

[![Docs](https://camo.githubusercontent.com/5da426fb4eced26268ebe6bfd6b04d305aedd3d21be727471bb2b2f81002365d/68747470733a2f2f696d672e736869656c64732e696f2f62616467652f446f63732d677265656e3f7374796c653d666f722d7468652d6261646765266c6f676f3d6d6174657269616c666f726d6b646f6373266c6f676f436f6c6f723d7768697465)](https://mini-swe-agent.com/latest/) [![Slack](https://camo.githubusercontent.com/c4ef100d0d6aadcb5dbd2ade8ac33c6b90ade79f2c8c657048292dceffd30926/68747470733a2f2f696d672e736869656c64732e696f2f62616467652f536c61636b2d3441313534423f7374796c653d666f722d7468652d6261646765266c6f676f3d736c61636b266c6f676f436f6c6f723d7768697465)](https://join.slack.com/t/swe-bench/shared_invite/zt-36pj9bu5s-o3_yXPZbaH2wVnxnss1EkQ) [![PyPI - Version](https://camo.githubusercontent.com/b30fba5b527b84ec1d74646043132ff65c3cec0882ee68c49b82e6b1815462d3/68747470733a2f2f696d672e736869656c64732e696f2f707970692f762f6d696e692d7377652d6167656e743f7374796c653d666f722d7468652d6261646765266c6f676f3d707974686f6e266c6f676f436f6c6f723d7768697465266c6162656c436f6c6f723d626c61636b26636f6c6f723d6465657070696e6b)](https://pypi.org/project/mini-swe-agent/)

In 2024, we built [SWE-bench](https://github.com/swe-bench/SWE-bench) & [SWE-agent](https://github.com/swe-agent/swe-agent) and helped kickstart the coding agent revolution.

We now ask: **What if our agent was 100x simpler, and still worked nearly as well?**

`mini` is

- **Widely adopted**: Used by Meta, NVIDIA, Essential AI, IBM, Nebius, Anyscale, Princeton University, Stanford University, and many more.
- **Minimal**: Just some 100 lines of python for the [agent class](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/agents/default.py) (and a bit more for the [environment](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/environments/local.py), [model](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/models/litellm_model.py), and [run script](https://github.com/SWE-agent/mini-swe-agent/blob/main/src/minisweagent/run/hello_world.py)) — no fancy dependencies!
- **Performant:** Scores >74% on the [SWE-bench verified benchmark](https://www.swebench.com/); starts much faster than Claude Code
- **Deployable:** Supports **local environments**, **docker/podman**, **singularity/apptainer**, **bublewrap**, **contree**, and more
- **Compatible:** Supports all models via **litellm**, **openrouter**, **portkey**, and more. Support for `/completion` and `/response` endpoints, interleaved thinking etc.
- Built by the Princeton & Stanford team behind [SWE-bench](https://swebench.com/), [SWE-agent](https://swe-agent.com/), and more
- **Tested:** [![Codecov](https://camo.githubusercontent.com/04e93e4435b1bda6a0737a10897c8e7df697ecdd9b80c36cdcfd163a1e70a619/68747470733a2f2f696d672e736869656c64732e696f2f636f6465636f762f632f6769746875622f7377652d6167656e742f6d696e692d7377652d6167656e743f7374796c653d666c61742d737175617265)](https://codecov.io/gh/SWE-agent/mini-swe-agent)
More motivation (for research)

[SWE-agent](https://swe-agent.com/latest/) jump-started the development of AI agents in 2024. Back then, we placed a lot of emphasis on tools and special interfaces for the agent. However, one year later, as LMs have become more capable, a lot of this is not needed at all to build a useful agent! In fact, the `mini` agent

- **Does not have any tools other than bash** — it doesn't even need to use the tool-calling interface of the LMs. This means that you can run it with literally any model. When running in sandboxed environments you also don't need to take care of installing a single package — all it needs is bash.
- **Has a completely linear history** — every step of the agent just appends to the messages and that's it. So there's no difference between the trajectory and the messages that you pass on to the LM. Great for debugging & fine-tuning.
- **Executes actions with `subprocess.run`** — every action is completely independent (as opposed to keeping a stateful shell session running). This makes it trivial to execute the actions in sandboxes (literally just switch out `subprocess.run` with `docker exec`) and to scale up effortlessly. Seriously, this is [a big deal](https://mini-swe-agent.com/latest/faq/#why-no-shell-session), trust me.

This makes it perfect as a baseline system and for a system that puts the language model (rather than the agent scaffold) in the middle of our attention. You can see the result on the [SWE-bench (bash only)](https://www.swebench.com/) leaderboard, that evaluates the performance of different LMs with `mini`.

More motivation (as a tool)

Some agents are overfitted research artifacts. Others are UI-heavy frontend monsters.

The `mini` agent wants to be a hackable tool, not a black box.

- **Simple** enough to understand at a glance
- **Convenient** enough to use in daily workflows
- **Flexible** to extend

Unlike other agents (including our own [swe-agent](https://swe-agent.com/latest/)), it is radically simpler, because it:

- **Does not have any tools other than bash** — it doesn't even need to use the tool-calling interface of the LMs. Instead of implementing custom tools for every specific thing the agent might want to do, the focus is fully on the LM utilizing the shell to its full potential. Want it to do something specific like opening a PR? Just tell the LM to figure it out rather than spending time to implement it in the agent.
- **Executes actions with `subprocess.run`** — every action is completely independent (as opposed to keeping a stateful shell session running). This is [a big deal](https://mini-swe-agent.com/latest/faq/#why-no-shell-session) for the stability of the agent, trust me.
- **Has a completely linear history** — every step of the agent just appends to the messages that are passed to the LM in the next step and that's it. This is great for debugging and understanding what the LM is prompted with.
Should I use SWE-agent or mini-SWE-agent?

You should consider `mini-swe-agent` your default choice. In particular, you should use `mini-swe-agent` if

- You want a quick command line tool that works locally
- You want an agent with a very simple control flow
- You want even faster, simpler & more stable sandboxing & benchmark evaluations
- You are doing FT or RL and don't want to overfit to a specific agent scaffold

You should use `swe-agent` if

- You want to experiment with different sets of tools, each with their own interface
- You want to experiment with different history processors

What you get with both

- Excellent performance on SWE-Bench
- A trajectory browser

| [**CLI**](https://mini-swe-agent.com/latest/usage/mini/) (`mini`) | [**Batch inference**](https://mini-swe-agent.com/latest/usage/swebench/) |
| --- | --- |
| [![mini](https://github.com/SWE-agent/swe-agent-media/raw/main/media/mini/gif/mini.gif?raw=true)](https://github.com/SWE-agent/swe-agent-media/blob/main/media/mini/gif/mini.gif?raw=true) | [![swebench](https://github.com/SWE-agent/swe-agent-media/raw/main/media/mini/gif/swebench.gif?raw=true)](https://github.com/SWE-agent/swe-agent-media/blob/main/media/mini/gif/swebench.gif?raw=true) |
| [**Trajectory browser**](https://mini-swe-agent.com/latest/usage/inspector/) | [**Python bindings**](https://mini-swe-agent.com/latest/advanced/cookbook/) |
| [![inspector](https://github.com/SWE-agent/swe-agent-media/raw/main/media/mini/gif/inspector.gif?raw=true)](https://github.com/SWE-agent/swe-agent-media/blob/main/media/mini/gif/inspector.gif?raw=true) | ``` agent = DefaultAgent( LitellmModel(model_name=...), LocalEnvironment(), ) agent.run("Write a sudoku game") ``` |

## Let's get started!

**Option 1:** If you just want to try out the CLI (package installed in anonymous virtual environment)

```
pip install uv && uvx mini-swe-agent
# or
pip install pipx && pipx ensurepath && pipx run mini-swe-agent
```

**Option 2:** Install CLI & python bindings in current environment

```
pip install mini-swe-agent
mini  # run the CLI
```

**Option 3:** Install from source (developer setup)

```
git clone https://github.com/SWE-agent/mini-swe-agent.git
cd mini-swe-agent && pip install -e .
mini  # run the CLI
```

Read more in our [documentation](https://mini-swe-agent.com/latest/):

- [Quick start guide](https://mini-swe-agent.com/latest/quickstart/)
- [Using the `mini` CLI](https://mini-swe-agent.com/latest/usage/mini/)
- [Global configuration](https://mini-swe-agent.com/latest/advanced/global_configuration/)
- [Yaml configuration files](https://mini-swe-agent.com/latest/advanced/yaml_configuration/)
- [Power up with the cookbook](https://mini-swe-agent.com/latest/advanced/cookbook/)
- [FAQ](https://mini-swe-agent.com/latest/faq/)
- [Contribute!](https://mini-swe-agent.com/latest/contributing/)

## Attribution

If you found this work helpful, please consider citing the [SWE-agent paper](https://arxiv.org/abs/2405.15793) in your work:

```
@inproceedings{yang2024sweagent,
  title={{SWE}-agent: Agent-Computer Interfaces Enable Automated Software Engineering},
  author={John Yang and Carlos E Jimenez and Alexander Wettig and Kilian Lieret and Shunyu Yao and Karthik R Narasimhan and Ofir Press},
  booktitle={The Thirty-eighth Annual Conference on Neural Information Processing Systems},
  year={2024},
  url={https://arxiv.org/abs/2405.15793}
}
```

Our other projects: