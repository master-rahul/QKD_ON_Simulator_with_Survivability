import os
import random
import json

from core.sdn.generator.Request import Request


def create_request_file(config, file_name, directory="./data/"):
    os.makedirs(directory, exist_ok=True)

    num_request = config.NUM_REQUEST
    request_list = []

    for request_id in range(1, num_request + 1):
        source_node, destination_node = random.sample(config.NODES, 2)

        request = {
            "request_id": request_id,
            "source_node": source_node,
            "destination_node": destination_node,
            "slots_required": random.randint(config.MIN_SLOTS, config.MAX_SLOTS),
            "secret_key_rate": random.choice(config.SECRET_KEY_RATES),
            "acceptable_initial_delay": random.randint(
                config.MIN_ACCEPTABLE_INITIAL_DELAY,
                config.MAX_ACCEPTABLE_INITIAL_DELAY
            ),
        }

        request_list.append(request)

    path = os.path.join(directory, file_name)
    with open(path, "w") as f:
        json.dump(request_list, f, indent=2)

    print(f"✅ Request list created: {path}")
    return request_list

def fetch_request_list(config, file_name, directory="./data/"):
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, file_name)

    if os.path.exists(path):
        with open(path, "r") as f:
            request_list = json.load(f)
        print(f"📂 Loaded request file: {path}")
    else:
        request_list = create_request_file(config, file_name, directory)

    return request_list

def convert_requests_to_object(config, request_list):
    final_request_list = []
    for request in request_list:
        request_object = Request(request)
        final_request_list.append(request_object)
    return final_request_list