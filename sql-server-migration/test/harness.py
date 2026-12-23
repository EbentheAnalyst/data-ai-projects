"""Run a converted notebook with test inputs, without editing it, and catch what it returns."""
import re
import traceback


class Exit(Exception):
    pass


class Widgets:
    def __init__(self, given):
        self.given = {self.key(k): str(v) for k, v in given.items()}
        self.values, self.used = {}, set()

    @staticmethod
    def key(name):
        return re.sub(r"[^a-z0-9]", "", name.lower())

    def text(self, name, default="", label=None):
        self.values[name] = default

    def dropdown(self, name, default, choices=None, label=None):
        self.values[name] = default

    combobox = multiselect = dropdown

    def get(self, name):
        k = self.key(name)
        if k in self.given:
            self.used.add(k)
            return self.given[k]
        return self.values[name]

    def remove(self, name):
        self.values.pop(name, None)

    def removeAll(self):
        self.values.clear()


class Notebook:
    def exit(self, value=None):
        raise Exit(value)


class Tools:
    def __init__(self, given):
        self.widgets, self.notebook = Widgets(given), Notebook()


def plain(df):
    """Map points come back as text, so they can be compared."""
    geo = [f.name for f in df.schema.fields if "geo" in f.dataType.simpleString().lower()[:4]]
    return df.selectExpr(*[f"st_astext(`{c}`) AS `{c}`" if c in geo else f"`{c}`" for c in df.columns]) if geo else df


def run(spark, code, catalog, given):
    spark.sql(f"USE CATALOG {catalog}")
    spark.sql("USE SCHEMA default")
    shown, tools = [], Tools(given)

    def display(df=None, *a, **k):
        if hasattr(df, "columns"):
            shown.append((list(df.columns), [tuple(r) for r in plain(df).collect()] if hasattr(df, "collect") else df.values.tolist()))

    out = {"error": None, "exit": None, "shown": shown}
    env = out["env"] = {"spark": spark, "dbutils": tools, "display": display, "__name__": "__main__"}
    try:
        exec(compile(code, "converted", "exec"), env)
    except Exit as e:
        out["exit"] = e.args[0]
    except Exception as e:
        line = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename == "converted"]
        out["error"] = f"line {line[-1] if line else '?'}: {type(e).__name__}: {str(e).split('JVM stacktrace')[0].strip()[:400]}"
    out["unused"] = sorted(set(tools.widgets.given) - tools.widgets.used)
    return out
