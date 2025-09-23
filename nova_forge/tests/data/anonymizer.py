import faker
from typing import Dict, Any, List

class Anonymizer:
    """
    A utility class to anonymize sensitive data in test datasets.
    """
    def __init__(self):
        self.fake = faker.Faker()

    def anonymize_string(self, text: str, replacement_type: str = "name") -> str:
        """
        Anonymizes a string based on the replacement type.
        """
        if replacement_type == "name":
            return self.fake.name()
        elif replacement_type == "email":
            return self.fake.email()
        elif replacement_type == "address":
            return self.fake.address()
        elif replacement_type == "phone_number":
            return self.fake.phone_number()
        elif replacement_type == "ssn":
            return self.fake.ssn()
        elif replacement_type == "credit_card_number":
            return self.fake.credit_card_number()
        else:
            # Default to a generic placeholder or a faked word
            return self.fake.word()

    def anonymize_record(self, record: Dict[str, Any], schema: Dict[str, str]) -> Dict[str, Any]:
        """
        Anonymizes a single data record based on a provided schema.

        Args:
            record: The data record (dictionary) to anonymize.
            schema: A dictionary where keys are record fields and values are
                    the type of replacement to use (e.g., "name", "email").
        
        Returns:
            A new dictionary with anonymized data.
        """
        anonymized_record = record.copy()
        for field, replacement_type in schema.items():
            if field in anonymized_record and isinstance(anonymized_record[field], str):
                anonymized_record[field] = self.anonymize_string(anonymized_record[field], replacement_type)
            elif field in anonymized_record and isinstance(anonymized_record[field], dict):
                anonymized_record[field] = self.anonymize_record(anonymized_record[field], schema.get(field, {}))
            elif field in anonymized_record and isinstance(anonymized_record[field], list):
                anonymized_record[field] = [
                    self.anonymize_record(item, schema.get(field, {})) if isinstance(item, dict) else item
                    for item in anonymized_record[field]
                ]
        return anonymized_record

def main():
    """
    Demonstrates the Anonymizer class.
    """
    anonymizer = Anonymizer()

    # Example usage for a single record
    user_data = {
        "id": "user-123",
        "name": "John Doe",
        "email": "john.doe@example.com",
        "address": {
            "street": "123 Main St",
            "city": "Anytown",
            "zip": "12345"
        },
        "phone": "555-123-4567",
        "notes": "Some sensitive note here."
    }

    user_schema = {
        "name": "name",
        "email": "email",
        "address": {
            "street": "address",
            "city": "city",
            "zip": "postcode"
        },
        "phone": "phone_number",
        "notes": "word"
    }

    anonymized_user = anonymizer.anonymize_record(user_data, user_schema)
    print("Original User Data:", user_data)
    print("Anonymized User Data:", anonymized_user)

    # Example for a list of records
    task_data = [
        {
            "task_id": "task-001",
            "description": "Research sensitive topic A",
            "assigned_to": "alice@example.com"
        },
        {
            "task_id": "task-002",
            "description": "Process financial report B",
            "assigned_to": "bob@example.com"
        }
    ]

    task_schema = {
        "assigned_to": "email",
        "description": "sentence"
    }

    anonymized_tasks = [
        anonymizer.anonymize_record(task, task_schema) for task in task_data
    ]
    print("\nOriginal Task Data:", task_data)
    print("Anonymized Task Data:", anonymized_tasks)

if __name__ == "__main__":
    main()
