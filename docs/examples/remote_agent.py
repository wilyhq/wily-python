# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "browser-use>=1.0,<2",
# ]
# ///
"""An AI agent that browses in a remote wily browser: browser-use attaches to its `connect_url`.

    export WILY_API_KEY=wily_sk_…  ANTHROPIC_API_KEY=sk-ant-…
    uv run docs/examples/remote_agent.py "Find the population of Lisbon on Wikipedia"

The agent reads pages and clicks through CDP; the browser and its fingerprint live on the server. Add
`profile_id=…` to `session(...)` for an agent that works signed in as one of your profiles, and print
`browser.live_url` to watch it — or take over — while it runs. The model's calls are billed by its provider,
the browser's minutes by wily.
"""

import asyncio
import sys

from browser_use import Agent, Browser
from browser_use.llm import ChatAnthropic

from wily_client import RemoteBrowsers

MODEL = 'claude-sonnet-5-5'


async def main(task: str) -> None:
    with RemoteBrowsers() as remote, remote.session(timeout_s=900, metadata={'example': 'agent'}) as browser:
        agent = Agent(task=task, llm=ChatAnthropic(model=MODEL), browser=Browser(cdp_url=browser.connect_url))
        history = await agent.run(max_steps=25)
        print('answer:', history.final_result())
        print('pages it went through:', [n.url for n in remote.navigations(browser.id)][::-1])


if __name__ == '__main__':
    asyncio.run(main(' '.join(sys.argv[1:]) or 'Find the population of Lisbon on Wikipedia and answer with the number'))
