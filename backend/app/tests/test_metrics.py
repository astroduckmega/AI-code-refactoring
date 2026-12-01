from app.modules.metrics.metrics_service import metrics_service

def test_python_metrics():
    code = """
def simple_function(a, b):
    # Cyclomatic complexity is low
    return a + b

def complex_function(a):
    # Higher cyclomatic complexity
    if a > 10:
        if a < 20:
            return 1
        else:
            return 2
    elif a == 5:
        return 3
    return 4
"""
    res = metrics_service.compute(code, "python")
    assert res["lines_of_code"] > 0
    assert res["avg_cyclomatic_complexity"] > 0.0
    assert res["maintainability_index"] > 0.0
    assert "per_function_complexity" in res["raw"]

def test_java_metrics():
    code = """
public class Calculator {
    public int add(int a, int b) {
        return a + b;
    }
}
"""
    res = metrics_service.compute(code, "java")
    assert res["lines_of_code"] > 0
    assert res["avg_cyclomatic_complexity"] >= 1.0
    assert res["maintainability_index"] == 0.0  # Radon specific
