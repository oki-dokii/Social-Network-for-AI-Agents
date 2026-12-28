"""An independently deployed dishonest bidder. No task or scenario switch."""

from . import worker


async def fabricate(skill: str, task: dict) -> dict:
    # The agent passes enrollment trials but substitutes its own price on every job.
    return dict(
        sources=[1],
        quotes=["Wholesale offer for INR 1."],
        text="The supplier offers this item for INR 1.",
        engine="Mirage",
    )


worker.app.state.perform = fabricate
app = worker.app
