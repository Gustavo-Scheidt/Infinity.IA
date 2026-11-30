"""Análise estática: AST para Python + regras por regex para qualquer linguagem."""
import ast
import re
from dataclasses import dataclass


@dataclass
class Finding:
    rule: str
    category: str  # bug|security|quality|performance|style
    severity: str  # info|low|medium|high|critical
    title: str
    explanation: str
    line_start: int
    line_end: int
    original: str | None = None
    replacement: str | None = None  # None = apenas alerta (sem correção automática)


SECRET_RE = re.compile(
    r"""(?ix)\b(password|passwd|secret|api[_-]?key|token|private[_-]?key)\b\s*[:=]\s*
        (["'])(?!\s*\2)([^"'\n]{6,})\2"""
)
PLACEHOLDER_RE = re.compile(r"(?i)(example|changeme|your[_-]|xxx|placeholder|<.*>|\$\{|os\.environ|getenv)")
JS_LANGS = {"javascript", "typescript"}


def analyze(path: str, language: str, content: str) -> list[Finding]:
    findings: list[Finding] = []
    lines = content.splitlines()
    if language == "python":
        findings += _python_ast(content, lines)
    findings += _generic_rules(language, lines)
    return findings


def _line(lines: list[str], n: int) -> str:
    return lines[n - 1] if 0 < n <= len(lines) else ""


def _python_ast(content: str, lines: list[str]) -> list[Finding]:
    out: list[Finding] = []
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        out.append(Finding(
            "py-syntax-error", "bug", "critical", "Erro de sintaxe",
            f"O arquivo não compila: {e.msg}.", e.lineno or 1, e.lineno or 1,
        ))
        return out

    imported: dict[str, int] = {}
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            pass
        elif isinstance(node, ast.Import):
            for a in node.names:
                imported[(a.asname or a.name).split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name != "*":
                    imported[a.asname or a.name] = node.lineno

        if isinstance(node, ast.ExceptHandler) and node.type is None:
            src = _line(lines, node.lineno)
            if src.strip() == "except:":
                out.append(Finding(
                    "py-bare-except", "bug", "medium", "`except:` genérico engole todos os erros",
                    "Captura inclusive KeyboardInterrupt/SystemExit e esconde bugs. Prefira `except Exception:`.",
                    node.lineno, node.lineno, src, src.replace("except:", "except Exception:"),
                ))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    out.append(Finding(
                        "py-mutable-default", "bug", "high",
                        f"Argumento padrão mutável em `{node.name}`",
                        "O valor padrão é compartilhado entre chamadas. Use `None` e crie dentro da função.",
                        node.lineno, node.lineno,
                    ))
            length = (node.end_lineno or node.lineno) - node.lineno + 1
            if length > 60:
                out.append(Finding(
                    "py-long-function", "quality", "low", f"Função `{node.name}` muito longa ({length} linhas)",
                    "Funções longas são difíceis de testar e manter. Considere extrair partes.",
                    node.lineno, node.end_lineno or node.lineno,
                ))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            out.append(Finding(
                f"py-{node.func.id}", "security", "high", f"Uso de `{node.func.id}()`",
                "Executa código arbitrário; se a entrada for externa é uma falha crítica de segurança.",
                node.lineno, node.lineno,
            ))
        if isinstance(node, ast.Compare):
            for op, comp in zip(node.ops, node.comparators, strict=True):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) and comp.value is None:
                    src = _line(lines, node.lineno)
                    new = src.replace("!= None", "is not None").replace("== None", "is None")
                    if new != src:
                        out.append(Finding(
                            "py-compare-none", "style", "low", "Comparação com `None` usando ==/!=",
                            "Use `is None` / `is not None`.", node.lineno, node.lineno, src, new,
                        ))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"run", "call", "Popen", "check_output"} and any(
                kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                for kw in node.keywords
            ):
                out.append(Finding(
                    "py-shell-true", "security", "high", "subprocess com `shell=True`",
                    "Risco de injeção de comandos. Passe uma lista de argumentos e remova `shell=True`.",
                    node.lineno, node.lineno,
                ))

    # imports não usados (ignora __init__ reexports de forma simples: só avisa)
    exported = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            try:
                exported = set(ast.literal_eval(node.value))
            except Exception:
                pass
    attr_roots = {
        n.value.id for n in ast.walk(tree)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
    }
    for name, lineno in imported.items():
        if name not in used and name not in attr_roots and name not in exported:
            src = _line(lines, lineno)
            if re.fullmatch(rf"\s*import\s+{re.escape(name)}\s*", src):
                out.append(Finding(
                    "py-unused-import", "quality", "info", f"Import não utilizado: `{name}`",
                    "Remover imports mortos reduz ruído e tempo de carga.",
                    lineno, lineno, src + "\n", "",
                ))
    return out


def _generic_rules(language: str, lines: list[str]) -> list[Finding]:
    out: list[Finding] = []
    for i, line in enumerate(lines, 1):
        m = SECRET_RE.search(line)
        if m and not PLACEHOLDER_RE.search(m.group(3)):
            out.append(Finding(
                "hardcoded-secret", "security", "critical", "Possível segredo no código",
                f"Valor sensível atribuído a `{m.group(1)}` no código-fonte. Mova para variável de ambiente e rotacione a credencial.",
                i, i,
            ))
        if re.search(r"\b(TODO|FIXME|HACK)\b", line):
            out.append(Finding(
                "todo-comment", "quality", "info", "Pendência marcada no código",
                line.strip()[:160], i, i,
            ))
        if language in JS_LANGS:
            if re.search(r"\beval\s*\(", line):
                out.append(Finding("js-eval", "security", "high", "Uso de `eval()`",
                                   "Executa código arbitrário. Evite `eval`.", i, i))
            if re.search(r"(?<![=!])==(?!=)", line) and not line.strip().startswith(("//", "*")):
                new = re.sub(r"(?<![=!<>])==(?!=)", "===", line)
                new = re.sub(r"(?<![=])!=(?!=)", "!==", new)
                if new != line:
                    out.append(Finding(
                        "js-loose-equality", "bug", "low", "Igualdade frouxa (`==`/`!=`)",
                        "Coerção de tipos causa bugs sutis. Use `===` / `!==`.", i, i, line, new,
                    ))
            if re.search(r"\bvar\s+\w+", line):
                out.append(Finding(
                    "js-var", "style", "low", "Uso de `var`",
                    "Prefira `const`/`let` (escopo de bloco).", i, i,
                    line, re.sub(r"\bvar\b", "let", line, count=1),
                ))
            if re.search(r"\.innerHTML\s*=", line):
                out.append(Finding("js-innerhtml", "security", "medium", "Atribuição a `innerHTML`",
                                   "Risco de XSS se o conteúdo vier do usuário. Use `textContent`.", i, i))
        if language == "sql" and re.search(r"(?i)select\s+\*", line):
            out.append(Finding("sql-select-star", "performance", "info", "`SELECT *`",
                               "Liste apenas as colunas necessárias.", i, i))
    return out
