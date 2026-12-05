import pytest

from app.agents.specialized import (
    TestAgent,
    VerifierAgent,
)
from app.models.review import ReviewFinding


TEST_DIFF = """
diff --git a/app/pricing.py b/app/pricing.py
index 111..222 100644
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -1,2 +1,5 @@
 def calculate_price(price, discount):
+    if discount == 0:
+        raise ValueError("discount cannot be zero")
+
     return price / discount
"""


@pytest.mark.asyncio
async def test_test_agent_analyzes_testing():
    agent = TestAgent()

    findings = await agent.analyze(TEST_DIFF)

    assert isinstance(findings, list)


@pytest.mark.asyncio
async def test_verifier_accepts_valid_finding():
    verifier = VerifierAgent()

    finding = ReviewFinding(
        severity="high",
        title="Division by zero risk",
        file="app/pricing.py",
        line=2,
        description=(
            "The calculation divides by discount "
            "without allowing zero."
        ),
        suggestion=(
            "Validate that discount is non-zero."
        ),
        confidence=0.95,
    )

    verified = await verifier.verify(
        diff=TEST_DIFF,
        findings=[finding],
    )

    assert isinstance(verified, list)