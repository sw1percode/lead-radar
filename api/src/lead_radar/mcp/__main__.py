"""Run the MCP server: `python -m lead_radar.mcp [--transport stdio|http]`.

DATABASE_URL must point at the SELECT-only role lead_radar_ro. stdout belongs to the stdio transport, so
logs go to stderr.
"""

import argparse
import asyncio

from lead_radar import db
from lead_radar.config import configure_logging, get_settings
from lead_radar.mcp.server import LeadBase, build_server, read_only
from lead_radar.profile import load_profile


async def serve(transport: str, host: str, port: int) -> None:
    settings = get_settings()
    configure_logging(settings)
    profile = load_profile(settings.profile_path)
    pool = await db.create_pool(settings.database_url.get_secret_value())
    async with pool:
        server = build_server(
            LeadBase(
                connect=read_only(pool),
                agency=profile.agency,
                hot_threshold=profile.hot_threshold,
                budget_usd=float(settings.llm_monthly_budget_usd),
            )
        )
        if transport == "stdio":
            await server.run_stdio_async()
        else:
            await server.run_streamable_http_async(host=host, port=port)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m lead_radar.mcp", description="Lead Radar MCP server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address")
    parser.add_argument("--port", type=int, default=8001, help="HTTP port; the endpoint is /mcp")
    args = parser.parse_args()
    asyncio.run(serve(args.transport, args.host, args.port))


if __name__ == "__main__":
    main()
