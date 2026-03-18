# src/config/request.py

class Request:
    def __init__(self, request):
        self.request_id = request["request_id"]
        self.pair_id = request["request_id"]   # 🔑 critical

        self.source_node = request["source_node"]
        self.destination_node = request["destination_node"]

        self.secret_key_rate = request["secret_key_rate"]
        self.acceptable_delay = request["acceptable_initial_delay"]

        self.secret_key_acquired = 0
        self.alloc = None
        
    def __repr__(self):
        return f"Request({self.__dict__})"