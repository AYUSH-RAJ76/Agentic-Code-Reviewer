import hashlib
import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.core.config import get_settings
from app.persistence.database import AsyncSessionLocal
from app.persistence.repositories import ReviewRepository
from app.github.inline_comment_publisher import (
    GitHubInlineCommentPublisher,
)
from app.github.review_publisher import GitHubReviewPublisher
from app.github.review_status_publisher import (
    GitHubReviewStatusPublisher,
)
from app.webhooks.deduplication import webhook_deduplicator


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/webhooks",
    tags=["GitHub Webhooks"],
)


SUPPORTED_PR_ACTIONS = {
    "opened",
    "reopened",
    "synchronize",
}


def verify_github_signature(
    payload: bytes,
    signature: str | None,
    secret: str,
) -> bool:
    """Verify GitHub's X-Hub-Signature-256 header."""

    if not signature or not signature.startswith("sha256="):
        return False

    expected_signature = (
        "sha256="
        + hmac.new(
            secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()
    )

    return hmac.compare_digest(
        expected_signature,
        signature,
    )


async def persist_review_result(
    *,
    owner: str,
    repo: str,
    pull_number: int,
    head_sha: str,
    result: dict[str, Any],
) -> None:
    """Persist a completed LangGraph review in the database."""

    findings = result.get(
        "verified_findings",
        result.get("final_findings", []),
    )

    if not isinstance(findings, list):
        findings = []

    branch = result.get("branch")
    if branch is not None and not isinstance(branch, str):
        branch = str(branch)

    summary = result.get("summary")
    if summary is not None and not isinstance(summary, str):
        summary = str(summary)

    risk = result.get("overall_risk")
    if risk is not None and not isinstance(risk, str):
        risk = str(risk)

    async with AsyncSessionLocal() as session:
        repository = ReviewRepository(session)

        review = await repository.save_review(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            head_sha=head_sha,
            branch=branch,
            status="completed",
            overall_risk=risk,
            summary=summary,
            findings=findings,
        )

        await repository.commit()

        logger.info(
            "Review persisted: id=%s %s/%s#%s sha=%s findings=%s",
            review.id,
            owner,
            repo,
            pull_number,
            head_sha,
            len(findings),
        )


async def trigger_review_graph(
    owner: str,
    repo: str,
    pull_number: int,
    head_sha: str,
    delivery_id: str | None = None,
) -> None:
    """
    Run the LangGraph review pipeline and publish
    review summary, inline findings, and commit statuses.

    Phase 5.4:
        Review summary publishing.

    Phase 5.5:
        Inline finding publishing.

    Phase 5.6:
        GitHub commit statuses.

    Phase 5.7:
        Webhook/review deduplication.

    Phase 5.8.4:
        Failure recovery and safe deduplication state
        management.

    Important:
        The entire pipeline is NOT blindly retried because
        it contains GitHub POST operations that can create
        duplicate comments/statuses.
    """

    from app.graph.graph import review_graph

    logger.info(
        "Starting LangGraph review for %s/%s#%s | "
        "sha=%s | delivery=%s",
        owner,
        repo,
        pull_number,
        head_sha,
        delivery_id,
    )

    status_publisher = GitHubReviewStatusPublisher()

    # Track whether the complete review pipeline succeeded.
    review_succeeded = False

    try:
        # ==================================================
        # Phase 5.6
        # Publish pending status
        # ==================================================

        try:
            await status_publisher.publish_status(
                owner=owner,
                repo=repo,
                sha=head_sha,
                state="pending",
                description="AI code review is running",
            )

        except Exception:
            # Pending status failure should not prevent
            # the actual review from running.
            logger.exception(
                "Failed to publish pending status for "
                "%s/%s#%s",
                owner,
                repo,
                pull_number,
            )

        # ==================================================
        # Run LangGraph review
        # ==================================================

        initial_state = {
            "owner": owner,
            "repo": repo,
            "pull_number": pull_number,
            "head_sha": head_sha,
        }

        result = await review_graph.ainvoke(
            initial_state
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Review graph returned an invalid result."
            )

        # ==================================================
        # Phase 6.7
        # Persist completed review and findings
        # ==================================================
        try:
            await persist_review_result(
                owner=owner,
                repo=repo,
                pull_number=pull_number,
                head_sha=head_sha,
                result=result,
            )
        except Exception:
            # Persistence failure must not discard a valid review
            # that can still be published to GitHub.
            logger.exception(
                "Failed to persist review for %s/%s#%s | sha=%s",
                owner,
                repo,
                pull_number,
                head_sha,
            )

        # ==================================================
        # Phase 5.4
        # Publish review summary
        # ==================================================

        publisher = GitHubReviewPublisher()

        comment = await publisher.post_review_comment(
            owner=owner,
            repo=repo,
            pull_number=pull_number,
            result=result,
        )

        logger.info(
            "GitHub review summary posted: %s",
            comment.get(
                "html_url",
                "URL unavailable",
            ),
        )

        # ==================================================
        # Phase 5.5
        # Publish inline findings
        # ==================================================

        findings: Any = result.get(
            "verified_findings",
            result.get(
                "final_findings",
                [],
            ),
        )

        if not isinstance(findings, list):
            logger.warning(
                "Review findings are not a list; "
                "skipping inline comments."
            )
            findings = []

        if findings:
            try:
                inline_publisher = (
                    GitHubInlineCommentPublisher()
                )

                inline_result = (
                    await inline_publisher.post_inline_comments(
                        owner=owner,
                        repo=repo,
                        pull_number=pull_number,
                        commit_id=head_sha,
                        findings=findings,
                    )
                )

                logger.info(
                    "Inline comments completed: "
                    "posted=%s skipped=%s errors=%s",
                    inline_result.get(
                        "posted",
                        0,
                    ),
                    inline_result.get(
                        "skipped",
                        0,
                    ),
                    len(
                        inline_result.get(
                            "errors",
                            [],
                        )
                    ),
                )

                # ------------------------------------------
                # Phase 5.8.4
                # Treat actual inline publishing errors
                # as a recoverable pipeline failure.
                # ------------------------------------------

                inline_errors = inline_result.get(
                    "errors",
                    [],
                )

                if inline_errors:
                    logger.warning(
                        "Inline comment publishing completed "
                        "with %s error(s) for %s/%s#%s",
                        len(inline_errors),
                        owner,
                        repo,
                        pull_number,
                    )

            except Exception:
                # The summary comment has already been posted.
                #
                # Therefore we do NOT restart the complete
                # pipeline here because doing so could create
                # a duplicate summary comment.
                logger.exception(
                    "Inline comment publishing failed for "
                    "%s/%s#%s",
                    owner,
                    repo,
                    pull_number,
                )

        # ==================================================
        # Calculate review risk
        # ==================================================

        verified_findings = result.get(
            "verified_findings",
            [],
        )

        if not isinstance(
            verified_findings,
            list,
        ):
            verified_findings = []

        risk = str(
            result.get(
                "overall_risk",
                "unknown",
            )
        ).lower()

        logger.info(
            "LangGraph review completed for %s/%s#%s | "
            "findings=%s | risk=%s | sha=%s",
            owner,
            repo,
            pull_number,
            len(verified_findings),
            risk,
            head_sha,
        )

        # ==================================================
        # Phase 5.6
        # Publish final status
        # ==================================================

        final_state = (
            "failure"
            if risk in {"high", "critical"}
            else "success"
        )

        await status_publisher.publish_status(
            owner=owner,
            repo=repo,
            sha=head_sha,
            state=final_state,
            description=(
                f"AI review completed. Risk: {risk}"
            ),
        )

        logger.info(
            "Final GitHub status published: %s | sha=%s",
            final_state,
            head_sha,
        )

        # ==================================================
        # Phase 5.8.4
        # Pipeline successfully completed.
        # ==================================================

        review_succeeded = True

    except Exception:
        # ==================================================
        # Pipeline failure
        # ==================================================

        logger.exception(
            "LangGraph review failed for "
            "%s/%s#%s | sha=%s | delivery=%s",
            owner,
            repo,
            pull_number,
            head_sha,
            delivery_id,
        )

        # --------------------------------------------------
        # Publish failure status
        # --------------------------------------------------

        try:
            await status_publisher.publish_status(
                owner=owner,
                repo=repo,
                sha=head_sha,
                state="error",
                description=(
                    "AI code review pipeline failed"
                ),
            )

        except Exception:
            logger.exception(
                "Failed to publish error status for "
                "%s/%s#%s",
                owner,
                repo,
                pull_number,
            )

    finally:
        # ==================================================
        # Phase 5.7 + 5.8.4
        # Update deduplication state.
        #
        # SUCCESS:
        #   Delivery becomes COMPLETED.
        #
        # FAILURE:
        #   Delivery becomes FAILED and can be retried
        #   according to the deduplicator's retry policy.
        # ==================================================

        try:
            webhook_deduplicator.complete(
                delivery_id=delivery_id,
                owner=owner,
                repo=repo,
                pull_number=pull_number,
                head_sha=head_sha,
                success=review_succeeded,
            )

            logger.info(
                "Webhook deduplication state updated: "
                "success=%s | %s/%s#%s | sha=%s | delivery=%s",
                review_succeeded,
                owner,
                repo,
                pull_number,
                head_sha,
                delivery_id,
            )

        except Exception:
            # Deduplication failure must not crash the
            # background task silently.
            logger.exception(
                "Failed to update webhook deduplication "
                "state for %s/%s#%s | sha=%s | delivery=%s",
                owner,
                repo,
                pull_number,
                head_sha,
                delivery_id,
            )


@router.post("/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_github_delivery: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
):
    """
    Receive and validate GitHub webhook events.

    Phase 5.1:
        Webhook signature verification.

    Phase 5.2:
        Pull request event detection.

    Phase 5.3:
        Schedule LangGraph review.

    Phase 5.4:
        Publish review summary.

    Phase 5.5:
        Publish inline findings.

    Phase 5.6:
        Publish GitHub commit statuses.

    Phase 5.7:
        Deduplicate webhook deliveries and PR-head reviews.

    Phase 5.8.4:
        Failure recovery through explicit
        deduplication state management.
    """

    settings = get_settings()
    webhook_secret = settings.github_webhook_secret

    # ======================================================
    # Validate webhook secret
    # ======================================================

    if not webhook_secret:
        logger.error(
            "GitHub webhook secret is not configured."
        )

        raise HTTPException(
            status_code=500,
            detail="Webhook secret is not configured.",
        )

    # ======================================================
    # Read raw request body
    # ======================================================

    payload = await request.body()

    # ======================================================
    # Verify GitHub signature
    # ======================================================

    if not verify_github_signature(
        payload=payload,
        signature=x_hub_signature_256,
        secret=webhook_secret,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid GitHub webhook signature.",
        )

    # ======================================================
    # Check GitHub event type
    # ======================================================

    if x_github_event != "pull_request":
        return {
            "status": "ignored",
            "reason": "Unsupported GitHub event.",
        }

    # ======================================================
    # Parse signed JSON
    # ======================================================

    try:
        event_data = json.loads(payload)

    except (
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload.",
        ) from exc

    if not isinstance(event_data, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload structure.",
        )

    # ======================================================
    # Validate action
    # ======================================================

    action = event_data.get("action")

    if action not in SUPPORTED_PR_ACTIONS:
        return {
            "status": "ignored",
            "reason": (
                "Unsupported pull request action: "
                f"{action}"
            ),
        }

    # ======================================================
    # Extract PR and repository
    # ======================================================

    pull_request = event_data.get(
        "pull_request"
    )

    repository = event_data.get(
        "repository"
    )

    if not isinstance(
        pull_request,
        dict,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Missing or invalid pull_request object."
            ),
        )

    if not isinstance(
        repository,
        dict,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Missing or invalid repository object."
            ),
        )

    # ======================================================
    # Validate repository owner
    # ======================================================

    owner_data = repository.get(
        "owner"
    )

    if not isinstance(
        owner_data,
        dict,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid repository owner information."
            ),
        )

    # ======================================================
    # Validate PR head
    # ======================================================

    head_data = pull_request.get(
        "head"
    )

    if not isinstance(
        head_data,
        dict,
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid pull request head information."
            ),
        )

    # ======================================================
    # Extract required fields
    # ======================================================

    owner = owner_data.get(
        "login"
    )

    repo = repository.get(
        "name"
    )

    pull_number = event_data.get(
        "number"
    )

    head_sha = head_data.get(
        "sha"
    )

    # ======================================================
    # Validate extracted PR information
    # ======================================================

    if (
        not isinstance(owner, str)
        or not owner.strip()
        or not isinstance(repo, str)
        or not repo.strip()
        or not isinstance(pull_number, int)
        or isinstance(pull_number, bool)
        or pull_number <= 0
        or not isinstance(head_sha, str)
        or not head_sha.strip()
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid pull request information."
            ),
        )

    # ======================================================
    # Phase 5.7
    # Claim webhook delivery/review
    # ======================================================

    try:
        claim_result = (
            webhook_deduplicator.claim(
                delivery_id=x_github_delivery,
                owner=owner,
                repo=repo,
                pull_number=pull_number,
                head_sha=head_sha,
            )
        )

    except Exception as exc:
        logger.exception(
            "Webhook deduplication claim failed."
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to safely register webhook "
                "delivery; retry later."
            ),
        ) from exc

    # ======================================================
    # Normalize deduplication result
    # ======================================================

    if isinstance(
        claim_result,
        tuple,
    ):
        claim_accepted = bool(
            claim_result[0]
        )

        claim_reason = (
            str(claim_result[1])
            if len(claim_result) > 1
            else (
                "Duplicate delivery or review."
            )
        )

    else:
        claim_accepted = bool(
            claim_result
        )

        claim_reason = (
            "Duplicate delivery or review."
        )

    # ======================================================
    # Duplicate webhook
    # ======================================================

    if not claim_accepted:
        logger.info(
            "Ignoring duplicate GitHub webhook: "
            "%s/%s#%s sha=%s delivery=%s",
            owner,
            repo,
            pull_number,
            head_sha,
            x_github_delivery,
        )

        return {
            "status": "ignored",
            "reason": claim_reason,
            "delivery_id": x_github_delivery,
            "head_sha": head_sha,
        }

    # ======================================================
    # Accepted webhook
    # ======================================================

    logger.info(
        "Accepted GitHub PR event: %s/%s#%s "
        "action=%s delivery=%s sha=%s",
        owner,
        repo,
        pull_number,
        action,
        x_github_delivery,
        head_sha,
    )

    # ======================================================
    # Schedule background review
    # ======================================================

    background_tasks.add_task(
        trigger_review_graph,
        owner=owner,
        repo=repo,
        pull_number=pull_number,
        head_sha=head_sha,
        delivery_id=x_github_delivery,
    )

    # ======================================================
    # Return immediately to GitHub
    # ======================================================

    return {
        "status": "accepted",
        "message": (
            "Pull request review scheduled."
        ),
        "event": "pull_request",
        "action": action,
        "delivery_id": x_github_delivery,
        "owner": owner,
        "repo": repo,
        "pull_number": pull_number,
        "head_sha": head_sha,
    }
