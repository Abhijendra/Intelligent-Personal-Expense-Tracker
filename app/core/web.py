"""Template rendering, flash messages and redirects shared by all routes."""
from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context

from app.core.config import BASE_DIR

templates = Jinja2Templates(directory=BASE_DIR / "templates")


@pass_context
def url_for(context, name: str, **params) -> str:
    """Flask-style url_for for templates: url_for('static', filename='css/x.css')."""
    if "filename" in params:
        params["path"] = params.pop("filename")
    return context["request"].app.url_path_for(name, **params)


templates.env.globals["url_for"] = url_for


def flash(request: Request, message: str, category: str = "info") -> None:
    request.session.setdefault("_flashes", []).append([category, message])


def render(request: Request, template: str, **context):
    """Render a template with the session and any pending flash messages."""
    context["session"] = request.session
    context["flashes"] = request.session.pop("_flashes", [])
    return templates.TemplateResponse(request, template, context)


def redirect(request: Request, route_name: str) -> RedirectResponse:
    # 303 so the browser always follows with GET (also after a POST)
    return RedirectResponse(request.app.url_path_for(route_name), status_code=303)
