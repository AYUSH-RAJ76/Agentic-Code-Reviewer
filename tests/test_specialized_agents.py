import pytest

from app.agents.specialized import BugAgent, SecurityAgent


BUG_DIFF = """
diff --git a/app/pricing.py b/app/pricing.py
index 111..222 100644
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -1,2 +1,4 @@
 def calculate_price(price, discount):
+    final_price = price / discount
+    return final_price
"""


SECURITY_DIFF = """
diff --git a/app/api.py b/app/api.py
index 111..222 100644
--- a/app/api.py
+++ b/app/api.py
@@ -1,2 +1,4 @@
 import subprocess
+
 def run_command(user_input):
+    subprocess.run(user_input, shell=True)
"""


@pytest.mark.asyncio
async def test_bug_agent_detects_bug():
    agent = BugAgent()

    findings = await agent.analyze(BUG_DIFF)

    assert len(findings) >= 1

    titles = " ".join(
        finding.title.lower()
        for finding in findings
    )

    descriptions = " ".join(
        finding.description.lower()
        for finding in findings
    )

    assert (
        "division" in titles
        or "zero" in titles
        or "division" in descriptions
        or "zero" in descriptions
    )


@pytest.mark.asyncio
async def test_security_agent_detects_command_injection():
    agent = SecurityAgent()

    findings = await agent.analyze(SECURITY_DIFF)

    assert len(findings) >= 1

    text = " ".join(
        (
            finding.title
            + " "
            + finding.description
        ).lower()
        for finding in findings
    )

    assert (
        "command injection" in text
        or "shell" in text
        or "injection" in text
        or "subprocess" in text
    )