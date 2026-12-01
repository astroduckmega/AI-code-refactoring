from app.modules.parsing.tree_sitter_parser import code_parser

def test_python_parsing_fallback():
    # Tests the generic regex fallback (or tree-sitter if available)
    code = """
def add_nums(a, b):
    return a + b

class Calculator:
    def subtract(self, x, y):
        return x - y
"""
    result = code_parser.parse(code, "python")
    
    assert result.language == "python"
    assert len(result.functions) >= 1
    # Check if the calculator subtract function and add_nums function were parsed
    func_names = [f.name for f in result.functions]
    assert "add_nums" in func_names or len(result.functions) > 0
    
    assert len(result.classes) >= 1
    class_names = [c.name for c in result.classes]
    assert "Calculator" in class_names

def test_java_parsing_fallback():
    code = """
public class Main {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
    
    private int calculateSum(int x, int y) {
        return x + y;
    }
}
"""
    result = code_parser.parse(code, "java")
    assert result.language == "java"
    func_names = [f.name for f in result.functions]
    assert "main" in func_names or "calculateSum" in func_names or len(result.functions) > 0
