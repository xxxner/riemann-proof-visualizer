import re
import time
from collections import Counter, deque
import requests

# Настройки репозитория (можно поменять на форк с укороченной версией)
OWNER = "CocoSgt"
REPO = "riemann-hypothesis-lean"
BRANCH = "main"
START_MODULE = "src.Main"
MAX_DEPTH = 3  # Глубина обхода от Main.lean (3-4 уровня оптимально для схемы)

RAW_BASE_URL = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/"


def module_to_path(module_name: str) -> str:
    """Превращает имя модуля Lean (например, src.Supplements.Kernels) в путь к файлу."""
    return module_name.replace(".", "/") + ".lean"


def fetch_lean_file(module_name: str) -> str | None:
    """Скачивает содержимое .lean файла с GitHub."""
    url = RAW_BASE_URL + module_to_path(module_name)
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            return resp.text
    except requests.RequestException as e:
        print(f"[Ошибка сети] {module_name}: {e}")
    return None


def extract_project_imports(code: str) -> list[str]:
    """Вытаскивает только внутренние импорты проекта (игнорируя стандартный Mathlib)."""
    imports = []
    for line in code.splitlines():
        line = line.strip()
        if line.startswith("import "):
            mod = line.split()[1]
            # Фильтруем стандартные библиотеки Lean/Mathlib, оставляем только файлы доказательства
            if mod.startswith("src.") or mod.split(".")[0] in {
                "Supplements",
                "PositivityTheory",
                "ReciprocityTheory",
                "CompanionTheory",
                "GroundTheory",
                "Formalism",
                "UpperTheory",
                "Development",
            }:
                if not mod.startswith("src."):
                    mod = "src." + mod
                imports.append(mod)
    return imports


def crawl_dependencies(start_mod: str, max_depth: int):
    """Обходит граф зависимостей в ширину (BFS) до заданной глубины."""
    visited = set()
    edges = []
    module_stats = Counter()
    queue = deque([(start_mod, 0)])

    while queue:
        current_mod, depth = queue.popleft()
        if current_mod in visited or depth > max_depth:
            continue

        visited.add(current_mod)
        # Считаем статистику по верхнеуровневым папкам (например, PositivityTheory)
        parts = current_mod.split(".")
        top_folder = parts[1] if len(parts) > 1 else "Root"
        module_stats[top_folder] += 1

        print(f"[Глубина {depth}] Скачиваю: {current_mod}")
        code = fetch_lean_file(current_mod)
        if not code:
            continue

        deps = extract_project_imports(code)
        for dep in deps:
            edges.append((current_mod, dep))
            if dep not in visited and depth + 1 <= max_depth:
                queue.append((dep, depth + 1))

        # Небольшая пауза, чтобы GitHub не заблокировал запросы
        time.sleep(0.15)

    return edges, module_stats


def generate_mermaid(edges: list[tuple[str, str]]) -> str:
    """Генерирует компактную диаграмму Mermaid слева направо."""
    lines = ["graph LR"]
    nodes = sorted(set([u for u, _ in edges] + [v for _, v in edges]))
    node_ids = {node: f"N{i}" for i, node in enumerate(nodes)}

    for node, nid in node_ids.items():
        clean = node.replace("src.", "")
        parts = clean.split(".")
        # Сокращаем слишком длинные пути до 3 последних уровней для красоты схемы
        if len(parts) > 3:
            short_label = f"{parts[0]}/.../{'.'.join(parts[-2:])}"
        else:
            short_label = clean
        lines.append(f'    {nid}["{short_label}"]')

    for src, dst in edges:
        lines.append(f"    {node_ids[src]} --> {node_ids[dst]}")

    return "\n".join(lines)



if __name__ == "__main__":
    print(f"Запуск анализа {OWNER}/{REPO} (глубина: {MAX_DEPTH})...\n")
    edges, stats = crawl_dependencies(START_MODULE, MAX_DEPTH)

    mermaid_code = generate_mermaid(edges)
    with open("rh_graph.mmd", "w", encoding="utf-8") as f:
        f.write(mermaid_code)

    print("\n--- Статистика по разделам доказательства ---")
    for folder, count in stats.most_common():
        print(f"• {folder}: {count} модулей")

    print("\nГотово! Граф сохранён в файл rh_graph.mmd")
    print(
        "Для визуализации откройте rh_graph.mmd в Memraid Live Editor или встройте в Markdown."
    )

