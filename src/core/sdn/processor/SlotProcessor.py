# src/core/sdn/SlotProcessor.py

import copy
import os
import time
import csv
import threading

class SlotProcessor(threading.Thread):
    def __init__(self,
                 config,
                 global_slot, 
                 global_slot_lock,
                 COUNTER,
                 COUNTER_LOCK,
                 TRAFFIC_LOAD, 
                 TRAFFIC_LOAD_LOCK,
                 tdm_matrix, 
                 tdm_matrix_lock,
                 links, 
                 failed_links,
                 failed_links_lock,
                 active_requests,
                 active_requests_lock,
                 unique_links,
                 unique_links_lock,
                 slot_process_event_start,
                 slot_process_event_end,
                 initial_request_queue,
                 initial_request_queue_lock,
                 link_failed_request_queue,
                 link_failed_request_queue_lock,
                 stop_event):
        super().__init__(daemon=True)
        self.stop_event = stop_event
        self.config = config
        
        self.global_slot = global_slot
        self.global_slot_lock = global_slot_lock

        self.COUNTER = COUNTER
        self.COUNTER_LOCK = COUNTER_LOCK

        self.TRAFFIC_LOAD = TRAFFIC_LOAD
        self.TRAFFIC_LOAD_LOCK = TRAFFIC_LOAD_LOCK
        
        self.tdm_matrix = tdm_matrix
        self.tdm_matrix_lock = tdm_matrix_lock
        
        self.links = links
        
        self.failed_links = failed_links
        self.failed_links_lock = failed_links_lock

        self.active_requests = active_requests
        self.active_requests_lock = active_requests_lock
        
        self.unique_links = unique_links
        self.unique_links_lock = unique_links_lock

        self.slot_process_event_start = slot_process_event_start
        self.slot_process_event_end = slot_process_event_end

        self.initial_request_queue = initial_request_queue
        self.initial_request_queue_lock = initial_request_queue_lock
        
        self.link_failed_request_queue = link_failed_request_queue
        self.link_failed_request_queue_lock = link_failed_request_queue_lock

#################################################################################################################################################################################################
    def process_slot_np(self):
        processed_requests = set()
        failed_request = 0

        # 1️⃣ Advance global slot (time moves forward)
        with self.global_slot_lock:
            current_slot = self.global_slot[0]
        
        slot_duration = self.config.SLOT_DURATION_SEC

        occupied_slots = 0
        used_wavelengths = set()
        total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS

        # Snapshot failed links
        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        # 2️⃣ Measure utilization BEFORE clearing
        with self.tdm_matrix_lock, self.active_requests_lock:
            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):

                    slot_entry = self.tdm_matrix[link][w][current_slot]
                    
                    if slot_entry is None:
                        continue

                    occupied_slots += 1
                    used_wavelengths.add(w)

                    req_id = slot_entry["request_id"]
                    is_last = slot_entry["is_last_slot"]

                    request = self.active_requests.get(req_id)
                    if request is None:
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    if req_id in processed_requests:
                        # Already processed so the acquired key is updated so no need to re-do it.
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    # ---------------- Active path ----------------
                    working_path = request.alloc["working_path"]
                    working_skr = request.alloc["working_skr"]
                    
                    affected = any(
                        tuple(sorted((u, v))) in failed_links
                        for u, v in zip(working_path[:-1], working_path[1:])
                    )
                    if affected:
                        failure_time = min(
                            max(self.config.FAILURE_TIME_IN_SLOT, 0.0),
                            slot_duration
                        )
                        bits = (working_skr * failure_time)
                        request.secret_key_acquired += bits
                        required_bits = (
                            request.secret_key_rate *
                            request.alloc["slots_required"]
                        )
                        success = request.secret_key_acquired >= required_bits
                        if not success:
                            failed_request += 1
                        
                        del self.active_requests[req_id]

                    else:
                        bits = working_skr * slot_duration
                        request.secret_key_acquired += bits
                        if is_last:
                            required_bits = (
                                request.secret_key_rate *
                                request.alloc["slots_required"]
                            )

                            success = request.secret_key_acquired >= required_bits
                            if not success:
                                failed_request += 1

                            print(
                                f"[COMPLETE] Req={req_id} slot={current_slot} "
                                f"status={'SUCCESS' if success else 'FAILED'} "
                                f"acquired={request.secret_key_acquired:.2f} "
                                f"required={required_bits:.2f}"
                            )

                            del self.active_requests[req_id]

                    processed_requests.add(req_id)

        slot_utilization = occupied_slots / total_slots
        wavelength_utilization = len(used_wavelengths) / self.config.NUM_WAVELENGTHS

        # 3️⃣ Read traffic load and counter safely
        with self.TRAFFIC_LOAD_LOCK:
            current_traffic_load = self.TRAFFIC_LOAD[0]

        with self.COUNTER_LOCK:
            counter = self.COUNTER[0]

        # 4️⃣ Write slot-wise metrics to CSV
        with self.csv_lock:
            with open(self.csv_path, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    current_traffic_load,
                    counter,
                    current_slot,
                    slot_utilization,
                    wavelength_utilization,
                    failed_request
                ])
        # 4️⃣ Clear this slot across all links and wavelengths
        with self.tdm_matrix_lock:
            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):
                    self.tdm_matrix[link][w][current_slot] = None

        with self.global_slot_lock:
            self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS
    
    
    def process_slot_np(self):

        # 1️⃣ Advance global slot (time moves forward)
        with self.global_slot_lock:
            current_slot = self.global_slot[0]
            self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS

        # 2️⃣ Measure utilization BEFORE clearing
        occupied_slots = 0
        total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS
        used_wavelengths = set()
        with self.tdm_matrix_lock:
            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):
                    total_slots += 1
                    if self.tdm_matrix[link][w][current_slot] is not None:
                        occupied_slots += 1
                        used_wavelengths.add(w)

        slot_utilization = occupied_slots / total_slots
        wavelength_utilization = len(used_wavelengths) / self.config.NUM_WAVELENGTHS

        # 3️⃣ Read traffic load and counter safely
        with self.TRAFFIC_LOAD_LOCK:
            current_traffic_load = self.TRAFFIC_LOAD[0]

        with self.COUNTER_LOCK:
            counter = self.COUNTER[0]

        # 4️⃣ Write slot-wise metrics to CSV
        with self.csv_lock:
            with open(self.csv_path, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    current_traffic_load,
                    counter,
                    current_slot,
                    slot_utilization,
                    wavelength_utilization
                ])
        # 4️⃣ Clear this slot across all links and wavelengths
        with self.tdm_matrix_lock:
            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):
                    self.tdm_matrix[link][w][current_slot] = None

#################################################################################################################################################################################################
    
    # def process_slot_dpp(self):
    #     processed_requests = set()
    #     failed_request = 0
    #     # =========================================================
    #     # 1️⃣ Advance global slot (discrete time step)
    #     # =========================================================
    #     with self.global_slot_lock:
    #         current_slot = self.global_slot[0]
            

    #     slot_duration = self.config.SLOT_DURATION_SEC

    #     occupied_slots = 0
    #     used_wavelengths = set()
    #     total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS

    #     # Snapshot failed links (do NOT hold lock during processing)
    #     with self.failed_links_lock:
    #         failed_links = set(self.failed_links)

    #     # =========================================================
    #     # 2️⃣ Process all slot contents (key accounting + switching)
    #     # =========================================================
    #     with self.tdm_matrix_lock, self.active_requests_lock:

    #         for link in self.tdm_matrix:
    #             for w in range(self.config.NUM_WAVELENGTHS):

    #                 slot_entry = self.tdm_matrix[link][w][current_slot]

    #                 if slot_entry is None:
    #                     continue

    #                 occupied_slots += 1
    #                 used_wavelengths.add(w)

    #                 req_id = slot_entry["request_id"]
    #                 is_last = slot_entry["is_last_slot"]

    #                 request = self.active_requests.get(req_id)

    #                 if request is None:
    #                     # Request already completed or removed
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue
                    

    #                 if request.request_id in processed_requests:
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue

    #                 # =================================================
    #                 # Determine currently active path
    #                 # =================================================
    #                 if request.alloc["working_active"]:
    #                     working_path = request.alloc["working_path"]
    #                     working_skr = request.alloc["working_skr"]
    #                 elif request.alloc["protection_active"]:
    #                     protection_skr = request.alloc["protection_skr"]
    #                     bits = protection_skr * slot_duration
    #                     request.secret_key_acquired += bits
    #                     processed_requests.add(req_id)
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue
    #                 else:
    #                     raise RuntimeError("Request has no active path")

    #                 # =================================================
    #                 # Check if working path is affected by failure
    #                 # =================================================
                    
    #                 affected = False
    #                 if request.alloc["working_active"]:
    #                     for u, v in zip(working_path[:-1], working_path[1:]):
    #                         if tuple(sorted((u, v))) in failed_links:
    #                             affected = True
    #                             break

    #                 # =================================================
    #                 # Case 1: Failure affects this request (one-time)
    #                 # =================================================
    #                 if affected and request.alloc["working_active"] and not request.alloc["switch_done"]:

    #                     # --- Failure detection time ---
    #                     working_distance = sum(
    #                         self.config.EDGES_DICT[tuple(sorted((u, v)))]
    #                         for u, v in zip(
    #                             request.alloc["working_path"][:-1],
    #                             request.alloc["working_path"][1:]
    #                         )
    #                     )
    #                     hops = len(request.alloc["working_path"]) - 1

    #                     detection_time = (
    #                         working_distance * self.config.PROPAGATION_DELAY_PER_KM
    #                         + hops * self.config.NODE_PROCESSING_TIME
    #                     )

    #                     # --- Protection propagation time ---
    #                     protection_distance = sum(
    #                         self.config.EDGES_DICT[tuple(sorted((u, v)))]
    #                         for u, v in zip(
    #                             request.alloc["protection_path"][:-1],
    #                             request.alloc["protection_path"][1:]
    #                         )
    #                     )

    #                     protection_propagation_time = (
    #                         protection_distance * self.config.PROPAGATION_DELAY_PER_KM
    #                     )

    #                     switching_time = detection_time + protection_propagation_time

    #                     failure_time = self.config.FAILURE_TIME_IN_SLOT

    #                     # Clamp times
    #                     failure_time = min(max(failure_time, 0.0), slot_duration)
    #                     switching_time = max(0.0, switching_time)

    #                     remaining_time = slot_duration - failure_time - switching_time
    #                     remaining_time = max(0.0, remaining_time)

    #                     # --- SKR values ---
                       
    #                     protection_skr = request.alloc["protection_skr"]

    #                     # --- Bits generated in this slot ---
    #                     bits = (working_skr * failure_time + protection_skr * remaining_time)
                        
    #                     # Permanently switch to protection
    #                     request.alloc["working_active"] = False
    #                     request.alloc["protection_active"] = True
    #                     request.alloc["switch_done"] = True

    #                 # =================================================
    #                 # Case 2: No failure (normal working operation)
    #                 # =================================================
    #                 else:
    #                     bits = working_skr * slot_duration

    #                 # =================================================
    #                 # Key accounting
    #                 # =================================================
    #                 request.secret_key_acquired += bits

    #                 # =================================================
    #                 # Completion check (only on last slot)
    #                 # =================================================
    #                 if is_last:
    #                     required_bits = (
    #                         request.secret_key_rate * request.alloc["slots_required"]
    #                     )

    #                     # Remove request regardless of success/failure
    #                     if request.secret_key_acquired < required_bits:
    #                         failed_request += 1

    #                     processed_requests.add(request.request_id)
    #                     del self.active_requests[req_id]
    #                 else :
    #                     processed_requests.add(request.request_id)
    #                 # Clear slot
    #                 self.tdm_matrix[link][w][current_slot] = None

    #     # =========================================================
    #     # 2.5️⃣ Global protection switching for idle requests
    #     # =========================================================
    #     with self.active_requests_lock, self.failed_links_lock:

    #         for req_id, request in self.active_requests.items():

    #             # Skip already switched or already on protection
    #             if not request.alloc["working_active"]:
    #                 continue

    #             if request.alloc["switch_done"]:
    #                 continue

    #             # Check if working path intersects failed links
    #             working_path = request.alloc["working_path"]
    #             affected = False

    #             for u, v in zip(working_path[:-1], working_path[1:]):
    #                 if tuple(sorted((u, v))) in self.failed_links:
    #                     affected = True
    #                     break

    #             if not affected:
    #                 continue

    #             # --- Perform switch WITHOUT key accounting ---
    #             request.alloc["working_active"] = False
    #             request.alloc["protection_active"] = True
    #             request.alloc["switch_done"] = True

    #     # =========================================================
    #     # 3️⃣ Utilization metrics
    #     # =========================================================
    #     slot_utilization = occupied_slots / total_slots
    #     wavelength_utilization = (
    #         len(used_wavelengths) / self.config.NUM_WAVELENGTHS
    #     )

    #     with self.TRAFFIC_LOAD_LOCK:
    #         current_traffic_load = self.TRAFFIC_LOAD[0]

    #     with self.COUNTER_LOCK:
    #         counter = self.COUNTER[0]

    #     with self.csv_lock:
    #         with open(self.csv_path, "a", newline="") as f:
    #             writer = csv.writer(f)
    #             writer.writerow([
    #                 current_traffic_load,
    #                 counter,
    #                 current_slot,
    #                 slot_utilization,
    #                 wavelength_utilization,
    #                 failed_request
    #             ])
    #     with self.global_slot_lock:
    #         self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS

    # def process_slot_dpp(self):
    #     processed_requests = set()
    #     failed_request = 0

    #     # =========================================================
    #     # 1️⃣ Read current slot (DO NOT advance yet)
    #     # =========================================================
    #     with self.global_slot_lock:
    #         current_slot = self.global_slot[0]

    #     slot_duration = self.config.SLOT_DURATION_SEC

    #     occupied_slots = 0
    #     used_wavelengths = set()
    #     total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS

    #     # Snapshot failed links
    #     with self.failed_links_lock:
    #         failed_links = set(self.failed_links)

    #     # ---------- SLOT START LOG ----------
    #     self.log_processing(
    #         f"[SLOT_START] slot={current_slot} "
    #         f"active_requests={len(self.active_requests)} "
    #         f"failed_links={list(failed_links)}"
    #     )

    #     # =========================================================
    #     # 2️⃣ Slot processing (key accounting + local switching)
    #     # =========================================================
    #     with self.tdm_matrix_lock, self.active_requests_lock:

    #         for link in self.tdm_matrix:
    #             for w in range(self.config.NUM_WAVELENGTHS):

    #                 slot_entry = self.tdm_matrix[link][w][current_slot]
    #                 if slot_entry is None:
    #                     continue

    #                 occupied_slots += 1
    #                 used_wavelengths.add(w)

    #                 req_id = slot_entry["request_id"]
    #                 is_last = slot_entry["is_last_slot"]

    #                 request = self.active_requests.get(req_id)
    #                 if request is None:
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue

    #                 if req_id in processed_requests:
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue

    #                 # ---------------- Active path ----------------
    #                 if request.alloc["working_active"]:
    #                     working_path = request.alloc["working_path"]
    #                     working_skr = request.alloc["working_skr"]
    #                 else:
    #                     # Already on protection
    #                     protection_skr = request.alloc["protection_skr"]
    #                     bits = protection_skr * slot_duration
    #                     request.secret_key_acquired += bits
    #                     processed_requests.add(req_id)
    #                     self.tdm_matrix[link][w][current_slot] = None
    #                     continue

    #                 # ---------------- Failure detection ----------------
    #                 affected = False
    #                 for u, v in zip(working_path[:-1], working_path[1:]):
    #                     if tuple(sorted((u, v))) in failed_links:
    #                         affected = True
    #                         break

    #                 # ---------------- Switching case ----------------
    #                 if affected and not request.alloc["switch_done"]:

    #                     working_distance = sum(
    #                         self.config.EDGES_DICT[tuple(sorted((u, v)))]
    #                         for u, v in zip(working_path[:-1], working_path[1:])
    #                     )
    #                     hops = len(working_path) - 1

    #                     detection_time = (
    #                         working_distance * self.config.PROPAGATION_DELAY_PER_KM +
    #                         hops * self.config.NODE_PROCESSING_TIME
    #                     )

    #                     protection_distance = sum(
    #                         self.config.EDGES_DICT[tuple(sorted((u, v)))]
    #                         for u, v in zip(
    #                             request.alloc["protection_path"][:-1],
    #                             request.alloc["protection_path"][1:]
    #                         )
    #                     )

    #                     switching_time = (
    #                         detection_time +
    #                         protection_distance * self.config.PROPAGATION_DELAY_PER_KM
    #                     )

    #                     failure_time = min(
    #                         max(self.config.FAILURE_TIME_IN_SLOT, 0.0),
    #                         slot_duration
    #                     )

    #                     remaining_time = max(
    #                         slot_duration - failure_time - switching_time,
    #                         0.0
    #                     )

    #                     protection_skr = request.alloc["protection_skr"]

    #                     bits = (
    #                         working_skr * failure_time +
    #                         protection_skr * remaining_time
    #                     )

    #                     # Perform switch
    #                     request.alloc["working_active"] = False
    #                     request.alloc["protection_active"] = True
    #                     request.alloc["switch_done"] = True

    #                     # ---------- SWITCH LOG ----------
    #                     self.log_processing(
    #                         f"[SWITCH] Req={req_id} slot={current_slot} "
    #                         f"failure_time={failure_time:.3e}s "
    #                         f"switching_time={switching_time:.3e}s "
    #                         f"bits={bits:.2f}"
    #                     )

    #                 else:
    #                     bits = working_skr * slot_duration

    #                 # ---------------- Key accounting ----------------
    #                 request.secret_key_acquired += bits

    #                 # ---------------- Completion ----------------
    #                 if is_last:
    #                     required_bits = (
    #                         request.secret_key_rate *
    #                         request.alloc["slots_required"]
    #                     )

    #                     status = (
    #                         "SUCCESS"
    #                         if request.secret_key_acquired >= required_bits
    #                         else "FAILED"
    #                     )

    #                     if status == "FAILED":
    #                         failed_request += 1

    #                     self.log_processing(
    #                         f"[COMPLETE] Req={req_id} slot={current_slot} "
    #                         f"status={status} "
    #                         f"acquired={request.secret_key_acquired:.2f} "
    #                         f"required={required_bits:.2f}"
    #                     )

    #                     del self.active_requests[req_id]

    #                 processed_requests.add(req_id)
    #                 self.tdm_matrix[link][w][current_slot] = None

    #     # =========================================================
    #     # 2.5️⃣ Global protection switching (idle requests)
    #     # =========================================================
    #     with self.active_requests_lock, self.failed_links_lock:

    #         for req_id, request in self.active_requests.items():

    #             if not request.alloc["working_active"]:
    #                 continue

    #             if request.alloc["switch_done"]:
    #                 continue

    #             working_path = request.alloc["working_path"]
    #             affected = any(
    #                 tuple(sorted((u, v))) in self.failed_links
    #                 for u, v in zip(working_path[:-1], working_path[1:])
    #             )

    #             if not affected:
    #                 continue

    #             request.alloc["working_active"] = False
    #             request.alloc["protection_active"] = True
    #             request.alloc["switch_done"] = True

    #             # ---------- GLOBAL SWITCH LOG ----------
    #             self.log_processing(
    #                 f"[GLOBAL_SWITCH] Req={req_id} slot={current_slot} "
    #                 f"reason=idle_on_failed_link"
    #             )

    #     # =========================================================
    #     # 3️⃣ Metrics
    #     # =========================================================
    #     slot_utilization = occupied_slots / total_slots
    #     wavelength_utilization = len(used_wavelengths) / self.config.NUM_WAVELENGTHS

    #     with self.TRAFFIC_LOAD_LOCK:
    #         current_traffic_load = self.TRAFFIC_LOAD[0]

    #     with self.COUNTER_LOCK:
    #         counter = self.COUNTER[0]

    #     with self.csv_lock:
    #         with open(self.csv_path, "a", newline="") as f:
    #             writer = csv.writer(f)
    #             writer.writerow([
    #                 current_traffic_load,
    #                 counter,
    #                 current_slot,
    #                 slot_utilization,
    #                 wavelength_utilization,
    #                 failed_request
    #             ])

    #     # ---------- SLOT END LOG ----------
    #     self.log_processing(
    #         f"[SLOT_END] slot={current_slot} "
    #         f"occupied_slots={occupied_slots} "
    #         f"failed_requests={failed_request}"
    #     )

    #     # =========================================================
    #     # 4️⃣ Advance slot ONLY AFTER everything
    #     # =========================================================
    #     with self.global_slot_lock:
    #         self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS

###################################################################################################################################################
    def process_slot_dpp(self):
        
        processed_requests = set()
        failed_request = 0

        # =========================================================
        # 1️⃣ Read current slot (DO NOT advance yet)
        # =========================================================
        with self.global_slot_lock:
            current_slot = self.global_slot[0]

        slot_duration = self.config.SLOT_DURATION_SEC

        occupied_slots = 0
        used_wavelengths = set()
        total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS

        # Snapshot failed links
        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        # ---------- SLOT START PRINT ----------
        print(
            f"[SLOT_START] slot={current_slot} "
            f"active_requests={len(self.active_requests)} "
            f"failed_links={list(failed_links)}"
        )

        # =========================================================
        # 2️⃣ Slot processing (key accounting + local switching)
        # =========================================================
        with self.tdm_matrix_lock, self.active_requests_lock:

            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):

                    slot_entry = self.tdm_matrix[link][w][current_slot]
                    
                    if slot_entry is None:
                        continue

                    occupied_slots += 1
                    used_wavelengths.add(w)

                    req_id = slot_entry["request_id"]
                    is_last = slot_entry["is_last_slot"]

                    request = self.active_requests.get(req_id)
                    if request is None:
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    if req_id in processed_requests:
                        # Already processed so the acquired key is updated so no need to re-do it.
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    # ---------------- Active path ----------------
                    if request.alloc["working_active"]:
                        working_path = request.alloc["working_path"]
                        working_skr = request.alloc["working_skr"]
                    else:
                        # Already on protection 
                        protection_skr = request.alloc["protection_skr"]
                        bits = protection_skr * slot_duration
                        request.secret_key_acquired += bits
                        processed_requests.add(req_id)
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    # ---------------- Failure detection ----------------
                    affected = any(
                        tuple(sorted((u, v))) in failed_links
                        for u, v in zip(working_path[:-1], working_path[1:])
                    )

                    # ---------------- Switching case (SLOT) ----------------
                    if affected and not request.alloc["switch_done"]:

                        working_distance = sum(
                            self.config.EDGES_DICT[tuple(sorted((u, v)))]
                            for u, v in zip(working_path[:-1], working_path[1:])
                        )
                        
                        hops = len(working_path) - 1

                        detection_time = (
                            working_distance * self.config.PROPAGATION_DELAY_PER_KM +
                            hops * self.config.NODE_PROCESSING_TIME
                        )

                        protection_distance = sum(
                            self.config.EDGES_DICT[tuple(sorted((u, v)))]
                            for u, v in zip(
                                request.alloc["protection_path"][:-1],
                                request.alloc["protection_path"][1:]
                            )
                        )

                        switching_time = (
                            detection_time +
                            protection_distance * self.config.PROPAGATION_DELAY_PER_KM
                        )

                        failure_time = min(
                            max(self.config.FAILURE_TIME_IN_SLOT, 0.0),
                            slot_duration
                        )

                        remaining_time = max(
                            slot_duration - failure_time - switching_time,
                            0.0
                        )

                        protection_skr = request.alloc["protection_skr"]

                        bits = (
                            working_skr * failure_time +
                            protection_skr * remaining_time
                        )

                        # Perform switch
                        request.alloc["working_active"] = False
                        request.alloc["protection_active"] = True
                        request.alloc["switch_done"] = True

                        # ---------- SLOT SWITCH PRINT ----------
                        print(
                            f"[SWITCH_SLOT] Req={req_id} slot={current_slot} "
                            f"failure_time={failure_time:.3e}s "
                            f"switching_time={switching_time:.3e}s "
                            f"working_bits={(working_skr * failure_time):.2f} "
                            f"protection_bits={(protection_skr * remaining_time):.2f} "
                            f"total_bits={bits:.2f}"
                        )

                    else:
                        bits = working_skr * slot_duration

                    # ---------------- Key accounting ----------------
                    request.secret_key_acquired += bits

                    # ---------------- Completion ----------------
                    if is_last:
                        required_bits = (
                            request.secret_key_rate *
                            request.alloc["slots_required"]
                        )

                        success = request.secret_key_acquired >= required_bits
                        if not success:
                            failed_request += 1

                        print(
                            f"[COMPLETE] Req={req_id} slot={current_slot} "
                            f"status={'SUCCESS' if success else 'FAILED'} "
                            f"acquired={request.secret_key_acquired:.2f} "
                            f"required={required_bits:.2f}"
                        )

                        del self.active_requests[req_id]

                    processed_requests.add(req_id)
                    self.tdm_matrix[link][w][current_slot] = None

        # =========================================================
        # 2.5️⃣ Global protection switching (idle requests)
        # =========================================================
        with self.active_requests_lock, self.failed_links_lock:

            for req_id, request in self.active_requests.items():

                if not request.alloc["working_active"]:
                    continue

                if request.alloc["switch_done"]:
                    continue

                working_path = request.alloc["working_path"]
                affected = any(
                    tuple(sorted((u, v))) in self.failed_links
                    for u, v in zip(working_path[:-1], working_path[1:])
                )

                if not affected:
                    continue

                request.alloc["working_active"] = False
                request.alloc["protection_active"] = True
                request.alloc["switch_done"] = True

                # ---------- GLOBAL SWITCH PRINT ----------
                print(
                    f"[SWITCH_GLOBAL] Req={req_id} slot={current_slot} "
                    f"reason=idle_on_failed_link"
                )

        # =========================================================
        # 3️⃣ Metrics
        # =========================================================
        slot_utilization = occupied_slots / total_slots
        wavelength_utilization = len(used_wavelengths) / self.config.NUM_WAVELENGTHS

        with self.TRAFFIC_LOAD_LOCK:
            current_traffic_load = self.TRAFFIC_LOAD[0]

        with self.COUNTER_LOCK:
            counter = self.COUNTER[0]

        with self.csv_lock:
            with open(self.csv_path, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    current_traffic_load,
                    counter,
                    current_slot,
                    slot_utilization,
                    wavelength_utilization,
                    failed_request
                ])

        # ---------- SLOT END PRINT ----------
        print(
            f"[SLOT_END] slot={current_slot} "
            f"occupied_slots={occupied_slots} "
            f"failed_requests={failed_request}"
        )

        # =========================================================
        # 4️⃣ Advance slot ONLY AFTER everything
        # =========================================================
        with self.global_slot_lock:
            self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS
#################################################################################################################################################################################################
    def process_slot_tskra_spp(self):

        processed_requests = set()
        failed_request = 0

        # =========================================================
        # 1️⃣ Read current slot (DO NOT advance yet)
        # =========================================================
        with self.global_slot_lock:
            current_slot = self.global_slot[0]

        slot_duration = self.config.SLOT_DURATION_SEC

        occupied_slots = 0
        used_wavelengths = set()
        total_slots = len(self.tdm_matrix) * self.config.NUM_WAVELENGTHS

        # Snapshot failed links
        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        print(
            f"[SLOT_START][SPP] slot={current_slot} "
            f"active_requests={len(self.active_requests)} "
            f"failed_links={list(failed_links)}"
        )

        # =========================================================
        # 2️⃣ Slot processing (key accounting + SPP switching)
        # =========================================================
        with self.tdm_matrix_lock, self.active_requests_lock:

            for link in self.tdm_matrix:
                for w in range(self.config.NUM_WAVELENGTHS):

                    slot_entry = self.tdm_matrix[link][w][current_slot]
                    if slot_entry is None:
                        continue

                    occupied_slots += 1
                    used_wavelengths.add(w)

                    req_id = slot_entry["request_id"]
                    is_last = slot_entry["is_last_slot"]

                    request = self.active_requests.get(req_id)
                    if request is None:
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    if req_id in processed_requests:
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    alloc = request.alloc
                    working_path = alloc["working_path"]
                    working_skr = alloc["working_skr"]
                    protection_path = alloc.get("protection_path", None)
                    has_protection = protection_path is not None

                    # =================================================
                    # If already on protection
                    # =================================================
                    if not alloc["working_active"]:
                        if has_protection:
                            bits = alloc["protection_skr"] * slot_duration
                        else:
                            # Single-SPP fallback behaves like NP
                            bits = working_skr * slot_duration

                        request.secret_key_acquired += bits
                        processed_requests.add(req_id)
                        self.tdm_matrix[link][w][current_slot] = None
                        continue

                    # =================================================
                    # Failure detection on working path
                    # =================================================
                    affected = any(
                        tuple(sorted((u, v))) in failed_links
                        for u, v in zip(working_path[:-1], working_path[1:])
                    )

                    # =================================================
                    # SPP Switching (only if protection exists)
                    # =================================================
                    if affected and not alloc["switch_done"] and has_protection:

                        # --- Detection time ---
                        working_distance = sum(
                            self.config.EDGES_DICT[tuple(sorted((u, v)))]
                            for u, v in zip(working_path[:-1], working_path[1:])
                        )
                        hops = len(working_path) - 1

                        detection_time = (
                            working_distance * self.config.PROPAGATION_DELAY_PER_KM +
                            hops * self.config.NODE_PROCESSING_TIME
                        )

                        # --- Protection propagation ---
                        protection_distance = sum(
                            self.config.EDGES_DICT[tuple(sorted((u, v)))]
                            for u, v in zip(protection_path[:-1], protection_path[1:])
                        )

                        # --- EXTRA SPP delay: OXC reconfiguration ---
                        num_oxc = max(len(protection_path) - 2, 0)
                        reconfig_time = num_oxc * self.config.NODE_PROCESSING_TIME

                        switching_time = (
                            detection_time +
                            protection_distance * self.config.PROPAGATION_DELAY_PER_KM +
                            reconfig_time
                        )

                        failure_time = min(
                            max(self.config.FAILURE_TIME_IN_SLOT, 0.0),
                            slot_duration
                        )

                        remaining_time = max(
                            slot_duration - failure_time - switching_time,
                            0.0
                        )

                        protection_skr = alloc["protection_skr"]

                        bits = (
                            working_skr * failure_time +
                            protection_skr * remaining_time
                        )

                        # Perform switch
                        alloc["working_active"] = False
                        alloc["protection_active"] = True
                        alloc["switch_done"] = True

                        print(
                            f"[SWITCH_SLOT][SPP] Req={req_id} slot={current_slot} "
                            f"failure_time={failure_time:.3e}s "
                            f"switching_time={switching_time:.3e}s "
                            f"oxc_reconfig={reconfig_time:.3e}s "
                            f"working_bits={(working_skr * failure_time):.2f} "
                            f"protection_bits={(protection_skr * remaining_time):.2f} "
                            f"total_bits={bits:.2f}"
                        )

                    else:
                        # No failure OR no protection available
                        bits = working_skr * slot_duration

                    # =================================================
                    # Key accounting
                    # =================================================
                    request.secret_key_acquired += bits

                    # =================================================
                    # Completion check
                    # =================================================
                    if is_last:
                        required_bits = (
                            request.secret_key_rate *
                            alloc["slots_required"]
                        )

                        success = request.secret_key_acquired >= required_bits
                        if not success:
                            failed_request += 1

                        print(
                            f"[COMPLETE][SPP] Req={req_id} slot={current_slot} "
                            f"status={'SUCCESS' if success else 'FAILED'} "
                            f"acquired={request.secret_key_acquired:.2f} "
                            f"required={required_bits:.2f}"
                        )

                        del self.active_requests[req_id]

                    processed_requests.add(req_id)
                    self.tdm_matrix[link][w][current_slot] = None

        # =========================================================
        # 3️⃣ Metrics
        # =========================================================
        slot_utilization = occupied_slots / total_slots
        wavelength_utilization = len(used_wavelengths) / self.config.NUM_WAVELENGTHS

        with self.TRAFFIC_LOAD_LOCK:
            current_traffic_load = self.TRAFFIC_LOAD[0]

        with self.COUNTER_LOCK:
            counter = self.COUNTER[0]

        with self.csv_lock:
            with open(self.csv_path, "a", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    current_traffic_load,
                    counter,
                    current_slot,
                    slot_utilization,
                    wavelength_utilization,
                    failed_request
                ])

        print(
            f"[SLOT_END][SPP] slot={current_slot} "
            f"occupied_slots={occupied_slots} "
            f"failed_requests={failed_request}"
        )

        # =========================================================
        # 4️⃣ Advance slot
        # =========================================================
        with self.global_slot_lock:
            self.global_slot[0] = (self.global_slot[0] + 1) % self.config.NUM_SLOTS

###################################################################################################################################################
    def run(self):

        self.csv_path = f"./metrics_slot/slot_metrics_raw_{self.config.ALLOCATION_STRATEGY}_{self.config.ROUTING_POLICY}_{self.config.WAVELENGTH_SELECTION_POLICY}.csv"
        self.csv_lock = threading.Lock()

        self.processing_log_path = f"./log/processing_{self.config.ALLOCATION_STRATEGY}_{self.config.ROUTING_POLICY}_{self.config.WAVELENGTH_SELECTION_POLICY}.log"
        self.processing_log_lock = threading.Lock()

        with open(self.csv_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "traffic_load",
                "counter",
                "slot_index",
                "slot_utilization",
                "wavelength_utilization",
                "failed_request"
        ])
        while not self.stop_event.is_set():

            if not self.slot_process_event_start.wait(timeout=0.5):
                continue

            if self.stop_event.is_set():
                break
            
            if self.config.ALLOCATION_STRATEGY == "NP":
                self.process_slot_np()
            elif self.config.ALLOCATION_STRATEGY == "DPP":
                self.process_slot_dpp()
            elif self.config.ALLOCATION_STRATEGY == "SPP":
                self.process_slot_spp()
            elif self.config.ALLOCATION_STRATEGY == "TSKRA_SPP":
                self.process_slot_tskra_spp()
            else :
                pass
            self.slot_process_event_start.clear()
            self.slot_process_event_end.set()