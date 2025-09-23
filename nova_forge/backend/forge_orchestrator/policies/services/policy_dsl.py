"""Policy DSL framework with parser and validator."""

from __future__ import annotations

import re
import logging
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger("nova_forge.policies.dsl")


class TokenType(Enum):
    """DSL token types."""
    KEYWORD = "keyword"
    IDENTIFIER = "identifier"
    STRING = "string"
    NUMBER = "number"
    OPERATOR = "operator"
    DELIMITER = "delimiter"
    NEWLINE = "newline"
    EOF = "eof"


@dataclass
class Token:
    """DSL token."""
    type: TokenType
    value: str
    line: int
    column: int


@dataclass
class PolicyRule:
    """Parsed policy rule."""
    name: str
    conditions: List[Dict[str, Any]]
    actions: List[Dict[str, Any]]
    metadata: Dict[str, Any] = None


@dataclass
class ValidationError:
    """Policy validation error."""
    message: str
    line: int
    column: int
    severity: str = "error"  # error, warning, info


class PolicyLexer:
    """DSL lexer for tokenizing policy language."""

    def __init__(self):
        self.keywords = {
            'policy', 'rule', 'allow', 'deny', 'if', 'else', 'and', 'or', 'not',
            'in', 'contains', 'matches', 'resource', 'action', 'subject',
            'context', 'role', 'permission', 'attribute', 'true', 'false'
        }

        self.operators = {
            '==', '!=', '<', '>', '<=', '>=', '&&', '||', '!', '+', '-', '*', '/', '%'
        }

        self.delimiters = {'{', '}', '(', ')', '[', ']', ',', ';', ':', '.'}

    def tokenize(self, text: str) -> List[Token]:
        """Tokenize DSL text into tokens."""
        tokens = []
        lines = text.split('\n')

        for line_num, line in enumerate(lines, 1):
            column = 1
            i = 0

            while i < len(line):
                # Skip whitespace
                if line[i].isspace():
                    i += 1
                    column += 1
                    continue

                # Skip comments
                if line[i:i+2] == '//':
                    break

                # String literals
                if line[i] in ['"', "'"]:
                    quote = line[i]
                    start = i
                    i += 1
                    while i < len(line) and line[i] != quote:
                        if line[i] == '\\':
                            i += 2  # Skip escaped character
                        else:
                            i += 1

                    if i < len(line):
                        i += 1  # Include closing quote

                    value = line[start:i]
                    tokens.append(Token(TokenType.STRING, value, line_num, column))
                    column += len(value)
                    continue

                # Numbers
                if line[i].isdigit():
                    start = i
                    while i < len(line) and (line[i].isdigit() or line[i] == '.'):
                        i += 1

                    value = line[start:i]
                    tokens.append(Token(TokenType.NUMBER, value, line_num, column))
                    column += len(value)
                    continue

                # Operators (check two-character operators first)
                if i + 1 < len(line) and line[i:i+2] in self.operators:
                    value = line[i:i+2]
                    tokens.append(Token(TokenType.OPERATOR, value, line_num, column))
                    i += 2
                    column += 2
                    continue

                if line[i] in {op[0] for op in self.operators if len(op) == 1}:
                    value = line[i]
                    tokens.append(Token(TokenType.OPERATOR, value, line_num, column))
                    i += 1
                    column += 1
                    continue

                # Delimiters
                if line[i] in self.delimiters:
                    value = line[i]
                    tokens.append(Token(TokenType.DELIMITER, value, line_num, column))
                    i += 1
                    column += 1
                    continue

                # Identifiers and keywords
                if line[i].isalpha() or line[i] == '_':
                    start = i
                    while i < len(line) and (line[i].isalnum() or line[i] == '_'):
                        i += 1

                    value = line[start:i]
                    token_type = TokenType.KEYWORD if value in self.keywords else TokenType.IDENTIFIER
                    tokens.append(Token(token_type, value, line_num, column))
                    column += len(value)
                    continue

                # Unknown character
                tokens.append(Token(TokenType.IDENTIFIER, line[i], line_num, column))
                i += 1
                column += 1

            # Add newline token
            if line.strip():  # Only add newline for non-empty lines
                tokens.append(Token(TokenType.NEWLINE, '\n', line_num, len(line) + 1))

        tokens.append(Token(TokenType.EOF, '', len(lines) + 1, 1))
        return tokens


class PolicyParser:
    """DSL parser for parsing tokenized policy language."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.current = 0
        self.errors: List[ValidationError] = []

    def parse(self) -> Dict[str, Any]:
        """Parse tokens into policy structure."""
        try:
            return self._parse_policy()
        except Exception as e:
            self.errors.append(ValidationError(
                message=f"Parse error: {str(e)}",
                line=self._current_token().line,
                column=self._current_token().column
            ))
            return {"errors": self.errors}

    def _current_token(self) -> Token:
        """Get current token."""
        if self.current < len(self.tokens):
            return self.tokens[self.current]
        return self.tokens[-1]  # EOF token

    def _peek_token(self, offset: int = 1) -> Token:
        """Peek at token ahead."""
        index = self.current + offset
        if index < len(self.tokens):
            return self.tokens[index]
        return self.tokens[-1]

    def _consume_token(self, expected_type: Optional[TokenType] = None) -> Token:
        """Consume and return current token."""
        token = self._current_token()

        if expected_type and token.type != expected_type:
            self.errors.append(ValidationError(
                message=f"Expected {expected_type}, got {token.type}",
                line=token.line,
                column=token.column
            ))

        if self.current < len(self.tokens) - 1:
            self.current += 1

        return token

    def _skip_newlines(self):
        """Skip newline tokens."""
        while self._current_token().type == TokenType.NEWLINE:
            self._consume_token()

    def _parse_policy(self) -> Dict[str, Any]:
        """Parse policy definition."""
        policy = {
            "name": "",
            "description": "",
            "rules": [],
            "metadata": {}
        }

        self._skip_newlines()

        # Parse policy header
        if self._current_token().value == "policy":
            self._consume_token(TokenType.KEYWORD)

            if self._current_token().type == TokenType.IDENTIFIER:
                policy["name"] = self._consume_token().value

        self._skip_newlines()

        # Parse rules
        while self._current_token().type != TokenType.EOF:
            if self._current_token().value == "rule":
                rule = self._parse_rule()
                if rule:
                    policy["rules"].append(rule)
            else:
                self._consume_token()  # Skip unknown tokens

            self._skip_newlines()

        return policy

    def _parse_rule(self) -> Optional[Dict[str, Any]]:
        """Parse a rule definition."""
        try:
            self._consume_token(TokenType.KEYWORD)  # 'rule'

            rule = {
                "name": "",
                "conditions": [],
                "actions": [],
                "metadata": {}
            }

            # Rule name
            if self._current_token().type == TokenType.IDENTIFIER:
                rule["name"] = self._consume_token().value

            self._skip_newlines()

            # Rule body
            if self._current_token().value == "{":
                self._consume_token(TokenType.DELIMITER)
                self._skip_newlines()

                while self._current_token().value != "}" and self._current_token().type != TokenType.EOF:
                    if self._current_token().value == "if":
                        conditions = self._parse_conditions()
                        rule["conditions"].extend(conditions)
                    elif self._current_token().value in ["allow", "deny"]:
                        action = self._parse_action()
                        if action:
                            rule["actions"].append(action)
                    else:
                        self._consume_token()  # Skip unknown tokens

                    self._skip_newlines()

                if self._current_token().value == "}":
                    self._consume_token(TokenType.DELIMITER)

            return rule

        except Exception as e:
            self.errors.append(ValidationError(
                message=f"Error parsing rule: {str(e)}",
                line=self._current_token().line,
                column=self._current_token().column
            ))
            return None

    def _parse_conditions(self) -> List[Dict[str, Any]]:
        """Parse rule conditions."""
        conditions = []
        self._consume_token(TokenType.KEYWORD)  # 'if'

        # Parse condition expression
        condition = self._parse_expression()
        if condition:
            conditions.append(condition)

        return conditions

    def _parse_expression(self) -> Optional[Dict[str, Any]]:
        """Parse an expression."""
        left = self._parse_primary()

        while self._current_token().type == TokenType.OPERATOR:
            operator = self._consume_token().value
            right = self._parse_primary()

            left = {
                "type": "binary_op",
                "operator": operator,
                "left": left,
                "right": right
            }

        return left

    def _parse_primary(self) -> Optional[Dict[str, Any]]:
        """Parse primary expression."""
        token = self._current_token()

        if token.type == TokenType.IDENTIFIER:
            name = self._consume_token().value

            # Check for dot notation (e.g., subject.role)
            if self._current_token().value == ".":
                self._consume_token(TokenType.DELIMITER)
                if self._current_token().type == TokenType.IDENTIFIER:
                    attribute = self._consume_token().value
                    return {
                        "type": "attribute_access",
                        "object": name,
                        "attribute": attribute
                    }

            return {
                "type": "identifier",
                "name": name
            }

        elif token.type == TokenType.STRING:
            value = self._consume_token().value
            return {
                "type": "string",
                "value": value.strip('"\'')
            }

        elif token.type == TokenType.NUMBER:
            value = self._consume_token().value
            return {
                "type": "number",
                "value": float(value) if '.' in value else int(value)
            }

        elif token.value == "(":
            self._consume_token(TokenType.DELIMITER)
            expr = self._parse_expression()
            if self._current_token().value == ")":
                self._consume_token(TokenType.DELIMITER)
            return expr

        return None

    def _parse_action(self) -> Optional[Dict[str, Any]]:
        """Parse rule action."""
        action_type = self._consume_token(TokenType.KEYWORD).value

        action = {
            "type": action_type,
            "conditions": [],
            "metadata": {}
        }

        # Parse optional conditions for the action
        if self._current_token().value == "if":
            conditions = self._parse_conditions()
            action["conditions"] = conditions

        return action


class PolicyValidator:
    """Validates parsed policy structure."""

    def __init__(self):
        self.errors: List[ValidationError] = []
        self.warnings: List[ValidationError] = []

    def validate(self, policy: Dict[str, Any]) -> Dict[str, Any]:
        """Validate policy structure and semantics."""
        self.errors = []
        self.warnings = []

        # Basic structure validation
        self._validate_structure(policy)

        # Semantic validation
        self._validate_semantics(policy)

        # Security validation
        self._validate_security(policy)

        return {
            "valid": len(self.errors) == 0,
            "errors": [{"message": e.message, "line": e.line, "column": e.column} for e in self.errors],
            "warnings": [{"message": w.message, "line": w.line, "column": w.column} for w in self.warnings],
            "suggestions": self._generate_suggestions(policy)
        }

    def _validate_structure(self, policy: Dict[str, Any]):
        """Validate basic policy structure."""
        if not policy.get("name"):
            self.errors.append(ValidationError("Policy must have a name", 1, 1))

        if not policy.get("rules"):
            self.warnings.append(ValidationError("Policy has no rules", 1, 1, "warning"))

        for i, rule in enumerate(policy.get("rules", [])):
            if not rule.get("name"):
                self.errors.append(ValidationError(f"Rule {i+1} must have a name", 1, 1))

            if not rule.get("actions"):
                self.warnings.append(ValidationError(f"Rule '{rule.get('name', i+1)}' has no actions", 1, 1, "warning"))

    def _validate_semantics(self, policy: Dict[str, Any]):
        """Validate policy semantics."""
        rule_names = set()

        for rule in policy.get("rules", []):
            rule_name = rule.get("name")

            # Check for duplicate rule names
            if rule_name in rule_names:
                self.errors.append(ValidationError(f"Duplicate rule name: {rule_name}", 1, 1))
            else:
                rule_names.add(rule_name)

            # Validate rule conditions
            self._validate_conditions(rule.get("conditions", []))

            # Validate rule actions
            self._validate_actions(rule.get("actions", []))

    def _validate_conditions(self, conditions: List[Dict[str, Any]]):
        """Validate rule conditions."""
        for condition in conditions:
            self._validate_expression(condition)

    def _validate_expression(self, expr: Dict[str, Any]):
        """Validate expression structure."""
        if not isinstance(expr, dict):
            return

        expr_type = expr.get("type")

        if expr_type == "binary_op":
            operator = expr.get("operator")
            if operator not in ["==", "!=", "<", ">", "<=", ">=", "&&", "||", "in", "contains"]:
                self.errors.append(ValidationError(f"Unknown operator: {operator}", 1, 1))

            # Recursively validate operands
            if "left" in expr:
                self._validate_expression(expr["left"])
            if "right" in expr:
                self._validate_expression(expr["right"])

        elif expr_type == "attribute_access":
            obj = expr.get("object")
            attr = expr.get("attribute")

            # Validate known objects and attributes
            valid_objects = {"subject", "resource", "action", "context"}
            if obj not in valid_objects:
                self.warnings.append(ValidationError(f"Unknown object: {obj}", 1, 1, "warning"))

    def _validate_actions(self, actions: List[Dict[str, Any]]):
        """Validate rule actions."""
        has_allow = any(action.get("type") == "allow" for action in actions)
        has_deny = any(action.get("type") == "deny" for action in actions)

        if has_allow and has_deny:
            self.warnings.append(ValidationError("Rule has both allow and deny actions", 1, 1, "warning"))

        if not has_allow and not has_deny:
            self.warnings.append(ValidationError("Rule has no allow or deny actions", 1, 1, "warning"))

    def _validate_security(self, policy: Dict[str, Any]):
        """Validate security aspects of the policy."""
        for rule in policy.get("rules", []):
            # Check for overly permissive rules
            actions = rule.get("actions", [])
            conditions = rule.get("conditions", [])

            allow_actions = [a for a in actions if a.get("type") == "allow"]
            if allow_actions and not conditions:
                self.warnings.append(ValidationError(
                    f"Rule '{rule.get('name')}' allows access without conditions",
                    1, 1, "warning"
                ))

    def _generate_suggestions(self, policy: Dict[str, Any]) -> List[str]:
        """Generate improvement suggestions."""
        suggestions = []

        if not policy.get("description"):
            suggestions.append("Consider adding a description to the policy")

        rule_count = len(policy.get("rules", []))
        if rule_count > 10:
            suggestions.append("Consider breaking large policies into smaller, focused policies")

        # Check for common patterns
        for rule in policy.get("rules", []):
            conditions = rule.get("conditions", [])
            if not conditions:
                suggestions.append(f"Rule '{rule.get('name')}' might benefit from explicit conditions")

        return suggestions


class PolicyDSLService:
    """Main service for policy DSL operations."""

    def __init__(self):
        self.lexer = PolicyLexer()
        self.validator = PolicyValidator()

    async def compile_to_rego(self, dsl_content: str) -> str:
        """Compile DSL to Rego policy language."""
        try:
            # Tokenize
            tokens = self.lexer.tokenize(dsl_content)

            # Parse
            parser = PolicyParser(tokens)
            policy = parser.parse()

            if parser.errors:
                raise ValueError(f"Parse errors: {[e.message for e in parser.errors]}")

            # Generate Rego
            return self._generate_rego(policy)

        except Exception as e:
            logger.error(f"DSL compilation failed: {e}")
            raise

    async def validate_dsl(self, dsl_content: str) -> Dict[str, Any]:
        """Validate DSL syntax and semantics."""
        try:
            # Tokenize
            tokens = self.lexer.tokenize(dsl_content)

            # Parse
            parser = PolicyParser(tokens)
            policy = parser.parse()

            # Add parse errors to validation
            validation_result = self.validator.validate(policy)

            if parser.errors:
                validation_result["errors"].extend([
                    {"message": e.message, "line": e.line, "column": e.column}
                    for e in parser.errors
                ])
                validation_result["valid"] = False

            return validation_result

        except Exception as e:
            logger.error(f"DSL validation failed: {e}")
            return {
                "valid": False,
                "errors": [{"message": str(e), "line": 1, "column": 1}],
                "warnings": [],
                "suggestions": []
            }

    def _generate_rego(self, policy: Dict[str, Any]) -> str:
        """Generate Rego code from parsed policy."""
        package_name = policy.get("name", "nova_forge_policy")
        rules = policy.get("rules", [])

        rego_lines = [
            f"package {package_name}",
            "",
            "default allow = false",
            ""
        ]

        for rule in rules:
            rego_rule = self._generate_rego_rule(rule)
            rego_lines.extend(rego_rule)
            rego_lines.append("")

        return "\n".join(rego_lines)

    def _generate_rego_rule(self, rule: Dict[str, Any]) -> List[str]:
        """Generate Rego code for a single rule."""
        rule_name = rule.get("name", "unnamed_rule")
        conditions = rule.get("conditions", [])
        actions = rule.get("actions", [])

        lines = []

        # Generate rule based on actions
        for action in actions:
            if action.get("type") == "allow":
                lines.append("allow {")

                # Add conditions
                for condition in conditions:
                    rego_condition = self._generate_rego_condition(condition)
                    if rego_condition:
                        lines.append(f"    {rego_condition}")

                # Add action-specific conditions
                for action_condition in action.get("conditions", []):
                    rego_condition = self._generate_rego_condition(action_condition)
                    if rego_condition:
                        lines.append(f"    {rego_condition}")

                lines.append("}")

        return lines

    def _generate_rego_condition(self, condition: Dict[str, Any]) -> Optional[str]:
        """Generate Rego condition from expression."""
        if not isinstance(condition, dict):
            return None

        condition_type = condition.get("type")

        if condition_type == "binary_op":
            left = self._generate_rego_expression(condition.get("left"))
            right = self._generate_rego_expression(condition.get("right"))
            operator = condition.get("operator")

            # Map DSL operators to Rego
            operator_map = {
                "==": "==",
                "!=": "!=",
                "<": "<",
                ">": ">",
                "<=": "<=",
                ">=": ">=",
                "&&": ";",  # Rego uses semicolon for AND
                "||": "or",
                "in": "in",
                "contains": "contains"
            }

            rego_op = operator_map.get(operator, operator)

            if rego_op == ";":
                return f"{left}\n    {right}"
            elif rego_op == "or":
                return f"({left}) or ({right})"
            else:
                return f"{left} {rego_op} {right}"

        return self._generate_rego_expression(condition)

    def _generate_rego_expression(self, expr: Dict[str, Any]) -> str:
        """Generate Rego expression."""
        if not isinstance(expr, dict):
            return str(expr)

        expr_type = expr.get("type")

        if expr_type == "identifier":
            return expr.get("name", "")

        elif expr_type == "string":
            return f'"{expr.get("value", "")}"'

        elif expr_type == "number":
            return str(expr.get("value", 0))

        elif expr_type == "attribute_access":
            obj = expr.get("object", "")
            attr = expr.get("attribute", "")

            # Map to Rego input structure
            if obj == "subject":
                return f"input.subject.{attr}"
            elif obj == "resource":
                return f"input.resource.{attr}"
            elif obj == "action":
                return f"input.action.{attr}"
            elif obj == "context":
                return f"input.context.{attr}"
            else:
                return f"input.{obj}.{attr}"

        return str(expr)