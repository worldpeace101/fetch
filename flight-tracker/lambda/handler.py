import json
import logging
import os
import uuid

import psycopg
import psycopg.rows

from auth import verify_jwt, AuthError
from check import process_route
from db import get_connection, get_active_routes, get_route, verify_route_owner
from email_sender import send_alert_email
from provider.factory import get_provider

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    db_url = os.environ["SUPABASE_DB_URL"]
    jwt_secret = os.environ["SUPABASE_JWT_SECRET"]

    provider = get_provider()
    check_run_id = str(uuid.uuid4())

    is_function_url = "requestContext" in event and "http" in event.get("requestContext", {})

    with psycopg.connect(db_url, row_factory=psycopg.rows.dict_row) as conn:
        if is_function_url:
            return _handle_check_now(event, conn, provider, check_run_id, jwt_secret)
        else:
            return _handle_scheduled(conn, provider, check_run_id)


def _handle_check_now(event, conn, provider, check_run_id, jwt_secret):
    try:
        auth_header = (event.get("headers") or {}).get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            return {"statusCode": 401, "body": json.dumps({"ok": False, "error": "Missing Authorization header"})}
        token = auth_header[7:]
        user_id = verify_jwt(token, jwt_secret)
    except AuthError as e:
        return {"statusCode": 401, "body": json.dumps({"ok": False, "error": str(e)})}

    try:
        body = json.loads(event.get("body") or "{}")
        route_id = body["route_id"]
    except (json.JSONDecodeError, KeyError):
        return {"statusCode": 400, "body": json.dumps({"ok": False, "error": "Missing route_id"})}

    if not verify_route_owner(conn, user_id, route_id):
        return {"statusCode": 403, "body": json.dumps({"ok": False, "error": "Route not found or not yours"})}

    route = get_route(conn, route_id)
    if not route:
        return {"statusCode": 404, "body": json.dumps({"ok": False, "error": "Route not found"})}

    stats = process_route(conn, provider, route, check_run_id, email_fn=send_alert_email)
    snapshots = (stats or {}).get("first_sightings", 0) + (stats or {}).get("new_lows", 0)
    return {"statusCode": 200, "body": json.dumps({"ok": True, "snapshots": snapshots})}


def _handle_scheduled(conn, provider, check_run_id):
    routes = get_active_routes(conn)
    logger.info("Scheduled run: %d active routes", len(routes))
    for route in routes:
        try:
            process_route(conn, provider, route, check_run_id, email_fn=send_alert_email)
        except Exception as e:
            logger.error("Error processing route %s: %s", route["id"], e, exc_info=True)
    return {"ok": True, "routes_processed": len(routes)}
