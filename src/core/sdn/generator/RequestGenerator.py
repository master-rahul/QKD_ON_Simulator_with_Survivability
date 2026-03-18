# src/core/reqeust_generator/RequestGenerator.py
import copy
import numpy as np
import threading
import random
import csv
from collections import deque

from core.sdn.generator.fetch_request import fetch_request_list
from core.sdn.generator.fetch_request import convert_requests_to_object


class RequestGenerator(threading.Thread):
    def __init__(self, 
                config,
                initial_request_queue, 
                initial_request_queue_lock,
                request_insert_event_start, 
                request_insert_event_end,
                global_slot,
                global_slot_lock, 
                COUNTER,
                COUNTER_LOCK,
                TRAFFIC_LOAD, 
                TRAFFIC_LOAD_LOCK,
                stop_event):
        
        super().__init__(daemon=True)
        self.stop_event = stop_event
        np.random.seed(44)
        
        self.config = config

        self.initial_request_queue = initial_request_queue
        self.initial_request_queue_lock = initial_request_queue_lock

        self.request_insert_event_start = request_insert_event_start
        self.request_insert_event_end = request_insert_event_end

        self.global_slot = global_slot
        self.global_slot_lock = global_slot_lock

        self.COUNTER = COUNTER
        self.COUNTER_LOCK = COUNTER_LOCK
        
        self.TRAFFIC_LOAD = TRAFFIC_LOAD
        self.TRAFFIC_LOAD_LOCK = TRAFFIC_LOAD_LOCK

        self.request_list = None

    def print_request(self):
        print(self.request_list[0])
    
    def print_initial_request_queue(self):
        with self.initial_request_queue_lock:
            print("Request Inserted : [", end ="")
            for request in self.initial_request_queue:
                print(request.request_id, end=", ")
            print("]")
            

    def calculate_requests_to_fetch(self):
        """Determine how many requests to fetch based on Poisson arrivals."""
        with self.TRAFFIC_LOAD_LOCK:
            # Step 1: Calculate mean arrivals per cycle (lambda)
            lambda_val = self.TRAFFIC_LOAD[0] / self.config.HOLDING_SLOTS
            num_requests = np.random.poisson(lambda_val)
            
            # Step 2: Draw random number of arrivals from Poisson distribution
            num_requests = np.random.poisson(lambda_val)
            
        return num_requests
        
    def fetch_requests_to_insert(self, num_of_request_to_fetch):
        request_batch = []
        for _ in range(min(num_of_request_to_fetch, len(self.request_pool))):
            request_batch.append(self.request_pool.popleft())
        return request_batch

    def enqueue_requests(self, request_batch):
        """Safely append fetched requests to the shared initial_request_queue"""
        with self.initial_request_queue_lock:
            self.initial_request_queue.extend(request_batch)


    def run(self):
        self.csv_path = f"./metrics_request/request_metrics_{self.config.ALLOCATION_STRATEGY}_{self.config.ROUTING_POLICY}_{self.config.WAVELENGTH_SELECTION_POLICY}.csv"
        self.csv_lock = threading.Lock()

        with open(self.csv_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "traffic_load",
                "counter",
                "num_of_request",
                "request_list",
        ])
        try:
            file_name= f"request_file.json"
            requests = fetch_request_list(self.config, file_name, directory="./data/")
            self.request_pool = deque(convert_requests_to_object(self.config, requests))

        except Exception as e:
            print(f"Exception@RequestGenerator: {e}")
        

        while not self.stop_event.is_set():

            triggered = self.request_insert_event_start.wait(timeout=0.5)
            if not triggered:
                continue

            num_of_request_to_fetch = self.calculate_requests_to_fetch()
            requests_batch = self.fetch_requests_to_insert(num_of_request_to_fetch)

            with self.global_slot_lock:
                for request in requests_batch:
                    request.arrival_time_in_slot = self.global_slot[0]
            self.enqueue_requests(requests_batch)

            if self.config.LOG_PRINT == True:
                self.print_initial_request_queue()

            with self.TRAFFIC_LOAD_LOCK:
                current_traffic_load = self.TRAFFIC_LOAD[0]

            with self.COUNTER_LOCK:
                counter = self.COUNTER[0]

            with self.initial_request_queue_lock:
                queue_ids = [req.request_id for req in self.initial_request_queue]
                queue_len = len(queue_ids)

            with self.csv_lock:
                with open(self.csv_path, "a", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        current_traffic_load,
                        counter,
                        queue_len,
                        queue_ids,
                    ])
            
            self.request_insert_event_start.clear()
            self.request_insert_event_end.set()
        del requests  # important
