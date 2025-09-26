import json
import yaml

def convert_openapi_to_postman(openapi_path: str, postman_path: str):
    """
    Converts an OpenAPI YAML file to a basic Postman Collection JSON file.
    This is a simplified conversion and may not support all OpenAPI features.
    """
    with open(openapi_path, 'r') as f:
        openapi_spec = yaml.safe_load(f)

    postman_collection = {
        "info": {
            "_postman_id": "", # Will generate dynamically
            "name": openapi_spec.get("info", {}).get("title", "API Collection"),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
        },
        "item": []
    }

    for path, path_item in openapi_spec.get("paths", {}).items():
        for method, operation in path_item.items():
            request_item = {
                "name": operation.get("summary", f"{method.upper()} {path}"),
                "request": {
                    "method": method.upper(),
                    "header": [],
                    "body": {
                        "mode": "raw",
                        "raw": "{}",
                        "options": {"raw": {"language": "json"}}
                    },
                    "url": {
                        "raw": "{{base_url}}" + path,
                        "host": ["{{base_url}}"],
                        "path": path.split('/')[1:]
                    }
                },
                "response": []
            }

            # Add parameters
            for param in operation.get("parameters", []) :
                if param["in"] == "header":
                    request_item["request"]["header"].append({
                        "key": param["name"],
                        "value": f"{{{{{param["name"]}}}}}" # Placeholder for Postman variable
                    })

            # Add request body example if available
            request_body = operation.get("requestBody", {})
            content = request_body.get("content", {})
            json_content = content.get("application/json", {})
            example = json_content.get("example")
            if example:
                request_item["request"]["body"]["raw"] = json.dumps(example, indent=2)

            postman_collection["item"].append(request_item)

    # Generate a simple Postman ID
    postman_collection["info"]["_postman_id"] = "c" + str(hash(json.dumps(postman_collection)))[1:20]

    with open(postman_path, 'w') as f:
        json.dump(postman_collection, f, indent=2)

def main():
    openapi_path = "docs/api/openapi.yaml"
    postman_path = "docs/api/postman_collection.json"
    convert_openapi_to_postman(openapi_path, postman_path)
    print(f"Successfully converted {openapi_path} to {postman_path}")

if __name__ == "__main__":
    main()


