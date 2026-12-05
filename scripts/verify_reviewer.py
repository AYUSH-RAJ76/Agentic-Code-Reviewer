import asyncio

from app.agents.reviewer import PRReviewer


TEST_CASES = {
    "BUG": """
diff --git a/app/pricing.py b/app/pricing.py
index 111..222 100644
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -1,3 +1,5 @@
 def calculate_discount(price, discount):
-    return price
+    final_price = price / discount
+    return final_price
""",

    "SECURITY": """
diff --git a/app/api.py b/app/api.py
index 111..222 100644
--- a/app/api.py
+++ b/app/api.py
@@ -1,3 +1,5 @@
+import subprocess
+
 def run_command(user_input):
+    subprocess.run(user_input, shell=True)
""",

    "EDGE_CASE": """
diff --git a/app/users.py b/app/users.py
index 111..222 100644
--- a/app/users.py
+++ b/app/users.py
@@ -1,3 +1,5 @@
 def get_first_user(users):
+    user = users[0]
+    return user
""",

    "CLEAN": """
diff --git a/app/math.py b/app/math.py
index 111..222 100644
--- a/app/math.py
+++ b/app/math.py
@@ -1,2 +1,5 @@
 def add(a, b):
     return a + b
+
+def multiply(a, b):
+    return a * b
""",
}


async def main():
    reviewer = PRReviewer()

    for name, diff in TEST_CASES.items():
        print("\n" + "=" * 70)
        print(f"TEST CASE: {name}")
        print("=" * 70)

        try:
            result = await reviewer.review_diff(diff)

            print(f"\nSummary:")
            print(result.summary)

            print(f"\nOverall Risk:")
            print(result.overall_risk)

            print(f"\nFindings: {len(result.findings)}")

            for i, finding in enumerate(result.findings, start=1):
                print(f"\nFinding #{i}")
                print(f"  Severity:   {finding.severity}")
                print(f"  Title:      {finding.title}")
                print(f"  File:       {finding.file}")
                print(f"  Line:       {finding.line}")
                print(f"  Confidence: {finding.confidence}")
                print(f"  Description: {finding.description}")
                print(f"  Suggestion:  {finding.suggestion}")

        except Exception as exc:
            print(f"\nERROR: {exc}")


if __name__ == "__main__":
    asyncio.run(main())