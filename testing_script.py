# Data processing pipeline (buggy version)
import json

def load_data(path):
    try:
        data = json.load(open(path))
        print("Loaded", len(data), "rows")
        return data
    except Exception as e:
        print(f"Error loading data: {e}")
        return []

def clean_data(data):
    cleaned = []
    for row in data:
        if row["active"] == True:
            row["value"] = float(row["value"])
            cleaned.append(row)
    return cleaned

def calculate_stats(cleaned_data):
    total = 0
    count = 0
    avg = None

    for row in cleaned_data:
        total += row["value"]
        count += 1

    if count > 0:
        avg = total / count
    return avg

def write_results(avg_value):
    result = {
        "average": avg_value,
        "status": "success"
    }

    with open("results.json", "w") as f:
        f.write(json.dumps(result))

    return True

def main():
    file_path = "data.json"
    rows = load_data(file_path)
    cleaned = clean_data(rows)
    avg = calculate_stats(cleaned)
    print("Average:", avg)
    write_results(avg)
    print("Done!")

if __name__ == "__main__":
    main()