import logging

from app.core.logging import (
    configure_logging,
    request_id_context,
    review_context,
)


def test_configure_logging():

    configure_logging()

    logger = logging.getLogger(
        "test.logger"
    )

    assert logger is not None

    assert (
        logging.getLogger().level
        == logging.INFO
    )


def test_request_id_context():

    token = request_id_context.set(
        "test-request-123"
    )

    try:
        assert (
            request_id_context.get()
            == "test-request-123"
        )
    finally:
        request_id_context.reset(
            token
        )


def test_review_context():

    token = review_context.set(
        "review-123"
    )

    try:
        assert (
            review_context.get()
            == "review-123"
        )
    finally:
        review_context.reset(
            token
        )