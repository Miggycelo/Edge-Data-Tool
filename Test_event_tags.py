import json

with open("monitor_load_adc7ad07-0c7f-4fbd-b64d-3ab26251f385.json", "r") as f:
    data = json.load(f)

tags = sorted(set(item["tag"] for item in data))
print("Unique event tags found: ", tags)
