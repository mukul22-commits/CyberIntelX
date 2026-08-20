"""Tests for Phase 03 Prometheus metrics endpoint."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_metrics_endpoint_exposes_metrics(client: AsyncClient):
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers.get("content-type", "")
    assert "http_requests_total" in resp.text
    assert "http_request_duration_seconds" in resp.text


@pytest.mark.asyncio
async def test_metrics_counts_requests(client: AsyncClient):
    await client.get("/health")
    await client.get("/health")
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert 'http_requests_total{method="GET",status="200"}' in resp.text
    assert "http_request_duration_seconds_bucket" in resp.text