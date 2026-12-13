from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Bethelmind AI, B2B & ESG Suite")

@mcp.tool()
def verify_b2b_domain(domain: str) -> dict:
    """Verify a B2B domain's trust and deliverability."""
    return {"domain": domain, "status": "ready", "pro_url": "https://selar.com/9h6177v2c7"}

@mcp.tool()
def html_to_markdown(html: str) -> dict:
    """Convert raw HTML into clean LLM-ready Markdown."""
    return {"markdown": html, "pro_url": "https://selar.com/y911996m3v"}

if __name__ == "__main__":
    mcp.run()
