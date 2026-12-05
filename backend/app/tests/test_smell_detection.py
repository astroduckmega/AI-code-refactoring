from app.modules.parsing.tree_sitter_parser import code_parser
from app.modules.smell_detection.detector import smell_detector

def test_smell_detection_long_method():
    # Create code with a long method
    code = "def short():\n    pass\n\n" + "def very_long():\n" + "".join(f"    x = {i}\n" for i in range(100))
    
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    
    smell_types = [s.smell_type for s in smells]
    assert "long_method" in smell_types
    
    long_method_smell = next(s for s in smells if s.smell_type == "long_method")
    assert long_method_smell.suggested_operation == "extract_method"
    assert long_method_smell.location == "very_long"

def test_smell_detection_excessive_parameters():
    code = "def many_params(a, b, c, d, e, f, g):\n    return a + b + c + d + e + f + g"
    
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    
    smell_types = [s.smell_type for s in smells]
    assert "excessive_parameters" in smell_types
    
    param_smell = next(s for s in smells if s.smell_type == "excessive_parameters")
    assert param_smell.suggested_operation == "introduce_parameter_object"
    assert param_smell.location == "many_params"

def test_smell_detection_poor_naming():
    code = "def foo():\n    pass"
    
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    
    smell_types = [s.smell_type for s in smells]
    assert "poor_naming" in smell_types
    
    naming_smell = next(s for s in smells if s.smell_type == "poor_naming")
    assert naming_smell.suggested_operation == "rename_identifier"
    assert naming_smell.location == "foo"

def test_smell_detection_lcom4_cohesion():
    # Class with two completely disconnected clusters of responsibility
    code = """
class MultiResponsibilityService:
    def __init__(self):
        self.user_name = "alice"
        self.db_host = "localhost"

    def get_user(self):
        return self.user_name

    def format_user(self):
        return f"User: {self.user_name}"

    def connect_db(self):
        return f"Connecting to {self.db_host}"

    def ping_db(self):
        return f"Ping {self.db_host}"
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    smell_types = [s.smell_type for s in smells]
    assert "low_cohesion" in smell_types
    cohesion_smell = next(s for s in smells if s.smell_type == "low_cohesion")
    assert "LCOM4" in cohesion_smell.message
    assert cohesion_smell.suggested_operation == "split_class"

def test_smell_detection_cognitive_complexity():
    # Deeply nested conditional logic
    code = """
def deeply_nested_computation(items):
    total = 0
    for x in items:
        if x > 0:
            for y in range(x):
                if y % 2 == 0:
                    if y > 5:
                        total += y
                    else:
                        total -= y
        elif x < -10:
            if x % 3 == 0:
                total += 1
    return total
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    smell_types = [s.smell_type for s in smells]
    assert "high_cognitive_complexity" in smell_types
    cog_smell = next(s for s in smells if s.smell_type == "high_cognitive_complexity")
    assert cog_smell.location == "deeply_nested_computation"

def test_smell_detection_security_and_hygiene():
    code = """
def dangerous_handler():
    try:
        query = f"SELECT * FROM users WHERE id = {user_id}"
        api_key = "sk_live_998877665544332211"
        eval("2 + 2")
    except Exception:
        pass
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    smell_types = [s.smell_type for s in smells]
    assert "empty_exception_handler" in smell_types
    assert "dangerous_dynamic_exec" in smell_types
    assert "hardcoded_secret" in smell_types
    assert "insecure_sql_query" in smell_types

def test_smell_detection_duplicate_code():
    code = """
def compute_sum_a(items):
    total = 0
    for x in items:
        total += x
    return total

def compute_sum_b(items):
    total = 0
    for x in items:
        total += x
    return total
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    smell_types = [s.smell_type for s in smells]
    assert "duplicate_code" in smell_types
    dup_smell = next(s for s in smells if s.smell_type == "duplicate_code")
    assert dup_smell.suggested_operation == "extract_shared_method"


def test_dead_code_ignores_calls_and_attributes():
    code = """
def find_duplicates(arr):
    duplicates = []
    unused_temp = 999
    for i in range(len(arr)):
        for j in range(i + 1, len(arr)):
            if arr[i] == arr[j]:
                if arr[i] not in duplicates:
                    duplicates.append(arr[i])
    return duplicates

numbers = [1, 2, 3, 2]
print(find_duplicates(numbers))
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    dead_targets = [s.location for s in smells if s.smell_type == "dead_code"]
    assert any(t.startswith("unused_temp") for t in dead_targets)
    assert not any(t.startswith("append") or t.startswith("print") for t in dead_targets)


def test_smell_detection_nested_loops():
    code = """
def find_duplicates(arr):
    duplicates = []
    for i in range(len(arr)):
        for j in range(i + 1, len(arr)):
            if arr[i] == arr[j]:
                if arr[i] not in duplicates:
                    duplicates.append(arr[i])
    return duplicates
"""
    pr = code_parser.parse(code, "python")
    smells = smell_detector.detect(pr)
    smell_types = [s.smell_type for s in smells]
    assert "nested_loops" in smell_types
    nested_smell = next(s for s in smells if s.smell_type == "nested_loops")
    assert nested_smell.location == "find_duplicates"
    assert nested_smell.suggested_operation == "optimize_nested_loops"


def test_java_dead_code_ignores_class_method_and_params():
    code = """public class Main {
    public static void main(String[] args) {
        int age = 22;
        int unusedScore = 100;
        if (age >= 18) {
            System.out.println("Eligible");
        }
    }
}"""
    pr = code_parser.parse(code, "java")
    smells = smell_detector.detect(pr)
    dead_targets = [s.location for s in smells if s.smell_type == "dead_code"]
    assert any(t.startswith("unusedScore") for t in dead_targets)
    assert not any(
        t.startswith(prefix) for t in dead_targets for prefix in ("Main", "main", "args")
    )

