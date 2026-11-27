"""MCP server over stdio with the survey, catalog and fit tools (decisions 018, 022).

Needs the optional extra ``metalurgia[mcp]`` (the official ``mcp`` Python SDK, 2.x).
The SDK is imported only inside :func:`build_server`, so importing this module (or
``metalurgia``) never loads it. Start the server with the console script
``metalurgia-mcp`` or ``python -m metalurgia.mcp``.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any, Literal

from metalurgia._optional import install_hint
from metalurgia.errors import ConvergenceError
from metalurgia.mcp import tools

__all__ = ["build_server", "main"]

_HINT = (
    "the MCP server needs the official mcp SDK, which is not installed. Install the "
    f"optional extra with: {install_hint('mcp')}"
)

_INSTRUCTIONS = (
    "Mass balance of mineral processing plant surveys with the metalurgia library. Call "
    "survey_format to learn how to write a survey, analyze_survey to check a sampling "
    "plan (degrees of freedom, observability, redundancy), and reconcile_survey to "
    "reconcile the data. Every measurement needs a standard deviation. Call "
    "fit_cyclone_partition to fit a Plitt or Whiten partition curve to a classifier "
    "node of a reconciled survey, and list_models or get_model to read the model "
    "catalog: quote the model_id, its verification level and its expected accuracy "
    "(an empty list means no reported error, not zero error) with every result."
)


def _guard(func: Callable[..., dict[str, Any]], tool_error: type[Exception]) -> Any:
    """Turn the library's ``ValueError`` (and solver failures) into tool errors."""

    def call(*args: Any, **kwargs: Any) -> dict[str, Any]:
        try:
            return func(*args, **kwargs)
        except (ValueError, ConvergenceError, ImportError) as exc:
            raise tool_error(str(exc)) from exc

    return call


def build_server() -> Any:
    """Build the :class:`mcp.server.mcpserver.MCPServer` with the six tools.

    Raises:
        ImportError: If the ``mcp`` SDK is not installed; the message names the extra.
    """
    try:
        server_module = importlib.import_module("mcp.server.mcpserver")
    except ImportError as exc:
        raise ImportError(_HINT) from exc
    MCPServer = server_module.MCPServer
    ToolError = importlib.import_module("mcp.server.mcpserver.exceptions").ToolError
    ToolAnnotations = importlib.import_module("mcp.types").ToolAnnotations
    # The tools only read their input (a file or inline JSON) and return the same
    # result for the same input; they reach nothing outside the call.
    read_only = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)
    from metalurgia import __version__

    server = MCPServer(name="metalurgia", version=__version__, instructions=_INSTRUCTIONS)

    reconcile = _guard(tools.reconcile_survey, ToolError)
    analyze = _guard(tools.analyze_survey, ToolError)

    @server.tool(
        name="reconcile_survey", description=tools.RECONCILE_DESCRIPTION, annotations=read_only
    )
    def reconcile_survey(
        survey: dict[str, Any] | None = None,
        path: str | None = None,
        alpha: float = 0.05,
        bounds: bool = True,
        include_covariance: bool = False,
    ) -> dict[str, Any]:
        result: dict[str, Any] = reconcile(
            survey=survey,
            path=path,
            alpha=alpha,
            bounds=bounds,
            include_covariance=include_covariance,
        )
        return result

    @server.tool(
        name="analyze_survey", description=tools.ANALYZE_DESCRIPTION, annotations=read_only
    )
    def analyze_survey(
        survey: dict[str, Any] | None = None, path: str | None = None
    ) -> dict[str, Any]:
        result: dict[str, Any] = analyze(survey=survey, path=path)
        return result

    @server.tool(name="survey_format", description=tools.FORMAT_DESCRIPTION, annotations=read_only)
    def survey_format() -> dict[str, Any]:
        return tools.survey_format()

    models = _guard(tools.list_models, ToolError)
    model_entry = _guard(tools.get_model, ToolError)
    fit = _guard(tools.fit_cyclone_partition, ToolError)

    @server.tool(
        name="list_models", description=tools.LIST_MODELS_DESCRIPTION, annotations=read_only
    )
    def list_models(family: str | None = None) -> dict[str, Any]:
        result: dict[str, Any] = models(family=family)
        return result

    @server.tool(name="get_model", description=tools.GET_MODEL_DESCRIPTION, annotations=read_only)
    def get_model(model_id: str) -> dict[str, Any]:
        result: dict[str, Any] = model_entry(model_id)
        return result

    @server.tool(
        name="fit_cyclone_partition",
        description=tools.FIT_PARTITION_DESCRIPTION,
        annotations=read_only,
    )
    def fit_cyclone_partition(
        node: str,
        product: str,
        survey: dict[str, Any] | None = None,
        path: str | None = None,
        model: Literal["plitt", "whiten"] = "plitt",
        bypass_frac: float | None = None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = fit(
            survey=survey,
            path=path,
            node=node,
            product=product,
            model=model,
            bypass_frac=bypass_frac,
        )
        return result

    return server


def main() -> None:
    """Entry point of the ``metalurgia-mcp`` console script: serve over stdio."""
    build_server().run("stdio")


if __name__ == "__main__":  # pragma: no cover
    main()
