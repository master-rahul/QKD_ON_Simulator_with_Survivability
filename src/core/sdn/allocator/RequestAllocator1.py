# src/core/sdn/RequestAllocator.py

import copy
import csv
import os
import math
import random
import networkx as nx
import numpy as np
from functools import reduce
import threading
from collections import deque
from core.utils.path_loader import load_paths


class RequestAllocator(threading.Thread):
    def __init__(self, 
                 config,
                 network,
                 global_slot, 
                 global_slot_lock, 
                 COUNTER,
                 COUNTER_LOCK,
                 TRAFFIC_LOAD, 
                 TRAFFIC_LOAD_LOCK,
                 initial_request_queue, 
                 initial_request_queue_lock,
                 active_requests, 
                 active_requests_lock,
                 link_failed_request_queue,
                 link_failed_request_queue_lock,
                 tdm_matrix, 
                 tdm_matrix_lock, 
                 request_allocate_event_start,
                 request_allocate_event_end,
                 all_links, 
                 failed_links,
                 failed_links_lock, 
                 path_dictionary,
                 link_disjoint_path_dictionary,
                 link_disjoint_sorted_path_dictionary,
                 sorted_path_dictionary,
                 link_disjoint_path_pair_dict,
                stop_event):
        
        super().__init__(daemon=True)
        self.stop_event = stop_event
        
        self.config = config
        self.network = network

        self.global_slot = global_slot
        self.global_slot_lock = global_slot_lock

        self.COUNTER = COUNTER
        self.COUNTER_LOCK = COUNTER_LOCK

        self.TRAFFIC_LOAD = TRAFFIC_LOAD 
        self.TRAFFIC_LOAD_LOCK = TRAFFIC_LOAD_LOCK

        self.initial_request_queue = initial_request_queue
        self.initial_request_queue_lock = initial_request_queue_lock

        self.active_requests = active_requests
        self.active_requests_lock = active_requests_lock

        self.link_failed_request_queue = link_failed_request_queue
        self.link_failed_request_queue_lock = link_failed_request_queue_lock

        self.tdm_matrix = tdm_matrix
        self.tdm_matrix_lock = tdm_matrix_lock

        self.request_allocation_event_start = request_allocate_event_start
        self.request_allocation_event_end = request_allocate_event_end

        self.all_links = all_links
        self.failed_links = failed_links
        self.failed_links_lock = failed_links_lock
        
        if path_dictionary is None:
            self.path_dictionary = load_paths("./paths/all_simple_paths.json")
        else:
            self.path_dictionary = path_dictionary
        self.link_disjoint_path_dictionary = link_disjoint_path_dictionary
        self.link_disjoint_sorted_path_dictionary = link_disjoint_sorted_path_dictionary
        self.sorted_path_dictionary = sorted_path_dictionary
        self.link_disjoint_path_pair_dict = link_disjoint_path_pair_dict

    ###############################################################################################################################################
    def fetch_requests_to_allocate(self):
        """Fetch up to 'num_of_request_to_allocate' deepcopied requests from the request queue and remove them"""
        request_batch = []
        with self.initial_request_queue_lock:
            for _ in range(len(self.initial_request_queue)):
                req = self.initial_request_queue.popleft()  # remove from left (front of queue)
                request_batch.append(copy.deepcopy(req))
        return request_batch
    
    ############################################################################################################################################################
    def H2(self, x):
        x = np.clip(x, 1e-12, 1 - 1e-12)
        return -x*np.log2(x) - (1 - x)*np.log2(1 - x)
    
    def path_qber_skr_oxc_links(self, path_links):
        """Compute end-to-end SKR and QBER for a transparent-OXC multi-link path."""
        
        # Total fiber loss in dB
        total_fiber_loss_db = sum(self.config.EDGES_DICT[tuple(sorted(link))] * self.config.LOSS_IN_FIBER_PER_KM
                                for link in path_links)
        
        # OXC insertion loss (intermediate nodes only)
        num_oxc = max(len(path_links) - 1, 0)  # exclude source and destination
        total_oxc_loss_db = num_oxc * self.config.OXC_LOSS
       
        # Total path loss in dB
        total_loss_db = total_fiber_loss_db + total_oxc_loss_db
        
        # Effective end-to-end transmissivity
        eta_total = 10**(-total_loss_db / 10) * self.config.RECIEVER_DETECTION_EFFICIENY
        
        # Detection probabilities
        Q_signal = 1 - math.exp(-self.config.MEAN_PHOTON_COUNT * eta_total)
        Q = Q_signal + self.config.DARK_COUNT_PER_PULSE
        
        # QBER
        E = (self.config.BACKGROUND_ERROR * self.config.DARK_COUNT_PER_PULSE +
            self.config.MISALIGNMENT_ERROR * Q_signal) / Q
        
        # Per-pulse SKR
        h2 = self.H2(E)
        Rpp = self.config.SIFTING_FACTOR * Q * (1 - self.config.ERROR_CORRECTION_INEFFICIENCY * h2 - h2)
        Rpp = max(Rpp, 0.0)
        
        # SKR in bits per second
        skr_bps = Rpp * self.config.TRASMISSION_PULSE_RATE
        return skr_bps, E
    ###############################################################################################################################################
    # ROUTING 
    def _path_to_links(self, path):
        """Convert node-path to undirected link set"""
        return {
            tuple(sorted((u, v)))
            for u, v in zip(path[:-1], path[1:])
        }
    
    def _path_distance(self, path):
        """Total fiber length of a path"""
        return sum(
            self.config.EDGES_DICT[tuple(sorted((u, v)))]
            for u, v in zip(path[:-1], path[1:])
        )
    
    def _path_hops(self, path):
        return len(path) - 1
    
    def _path_residual_skr(self, path):
        """
        Bottleneck residual SKR along the path.
        Conservative and stable.
        """
        path_links = self._path_to_links(path)
        skr, _ = self.path_qber_skr_oxc_links(path_links)
        return skr
    
    def _path_load(self, path):
        """
        Simple load metric: number of occupied slots along the path.
        Lower is better.
        """
        load = 0
        with self.tdm_matrix_lock:
            for u, v in zip(path[:-1], path[1:]):
                link = tuple(sorted((u, v)))
                for w in range(self.config.NUM_WAVELENGTHS):
                    load += sum(slot is not None for slot in self.tdm_matrix[link][w])
        return load

    def _pair_distance(self, pair):
        w, p = pair
        return max(
            self._path_distance(w),
            self._path_distance(p)
        )

    def _pair_hops(self, pair):
        w, p = pair
        return max(
            self._path_hops(w),
            self._path_hops(p)
        )

    def _pair_residual_skr(self, pair):
        w, p = pair
        return min(
            self._path_residual_skr(w),
            self._path_residual_skr(p)
        )

    def _pair_load(self, pair):
        w, p = pair
        return max(
            self._path_load(w),
            self._path_load(p)
        )
###########################################################################################################################################################
    def find_route(self, path_list):
        """
        Select a route from feasible paths based on ROUTING_POLICY.
        Assumes SKR/QBER feasibility is already enforced.
        """

        if not path_list:
            return None

        policy = self.config.ROUTING_POLICY

        # 1️⃣ Random Feasible Routing
        if policy == "RFR":
            return random.choice(path_list)

        # 2️⃣ Minimum Distance Routing
        if policy == "MDR":
            return min(path_list, key=self._path_distance)

        # 3️⃣ Minimum Hop Routing
        if policy == "MHR":
            return min(path_list, key=self._path_hops)

        # 4️⃣ Load-Aware Routing (recommended main policy)
        if policy == "LAR":
            return min(
                path_list,
                key=lambda p: (
                    -self._path_residual_skr(p),  # maximize bottleneck SKR
                    self._path_hops(p),           # fewer hops
                    self._path_load(p)            # less congestion
                )
            )

        # 5️⃣ Mixed Policy (probabilistic)
        if policy == "MIX":
            policies = ["RFR", "MDR", "MHR", "LAR"]
            weights  = self.config.MIX_WEIGHTS  # e.g. [0.25, 0.25, 0.25, 0.25]
            chosen_policy = random.choices(policies, weights=weights, k=1)[0]

            # Recursive dispatch (safe, shallow)
            old_policy = self.config.ROUTING_POLICY
            self.config.ROUTING_POLICY = chosen_policy
            path = self.find_route(path_list)
            self.config.ROUTING_POLICY = old_policy
            return path

        raise ValueError(f"Unknown ROUTING_POLICY: {policy}")
    


    def find_route_pair(self, pair_list):
        """
        Select a (working_path, protection_path) pair
        based on ROUTING_POLICY.
        Assumes feasibility (SKR/QBER) is already checked.
        """

        if not pair_list:
            return None

        policy = self.config.ROUTING_POLICY

        # 1️⃣ Random Feasible Pair
        if policy == "RFR":
            return random.choice(pair_list)

        # 2️⃣ Minimum Distance Routing
        if policy == "MDR":
            return min(pair_list, key=self._pair_distance)

        # 3️⃣ Minimum Hop Routing
        if policy == "MHR":
            return min(pair_list, key=self._pair_hops)

        # 4️⃣ Load-Aware Routing (main contribution)
        if policy == "LAR":
            return min(
                pair_list,
                key=lambda pair: (
                    -self._pair_residual_skr(pair),  # maximize worst-path SKR
                    self._pair_hops(pair),           # fewer hops
                    self._pair_load(pair)            # less congestion
                )
            )

        # 5️⃣ Mixed Policy
        if policy == "MIX":
            policies = ["RFR", "MDR", "MHR", "LAR"]
            weights  = self.config.MIX_WEIGHTS

            chosen_policy = random.choices(policies, weights=weights, k=1)[0]

            old_policy = self.config.ROUTING_POLICY
            self.config.ROUTING_POLICY = chosen_policy
            pair = self.find_route_pair(pair_list)
            self.config.ROUTING_POLICY = old_policy

            return pair

        raise ValueError(f"Unknown ROUTING_POLICY: {policy}")

    ###############################################################################################################################################
    #WAVELENGTH 

    def calculated_valid_slot_ranges(self, required_slots):
        total_slots = self.config.NUM_SLOTS
        with self.global_slot_lock:
            current_slot = self.global_slot[0] 
        valid_ranges = []

        for start_offset in range(0, total_slots):
            start = (current_slot + start_offset) % total_slots
            slot_range = [(start + i) % total_slots for i in range(required_slots)]
            
            if current_slot in slot_range:
                continue
            valid_ranges.append(slot_range)

        for valid_range in valid_ranges:
            #print(valid_range)
            pass

        return valid_ranges

    def find_wavelength(self, route, required_slots):
        if not route:
            return None

        policy = self.config.WAVELENGTH_SELECTION_POLICY

        # Convert route to undirected links
        path_links = {
            tuple(sorted((u, v)))
            for u, v in zip(route[:-1], route[1:])
        }

        feasible_wavelengths = []

        # Step 1: find feasible wavelengths
        with self.tdm_matrix_lock:
            valid_slot_ranges = self.calculated_valid_slot_ranges(required_slots)

            for w in range(self.config.NUM_WAVELENGTHS):
                wavelength_ok = False

                # try each valid contiguous slot range
                for slot_range in valid_slot_ranges:
                    range_ok = True

                    # check this slot_range across all links
                    for link in path_links:
                        for s in slot_range:
                            if self.tdm_matrix[link][w][s] is not None:
                                range_ok = False
                                break
                        if not range_ok:
                            break

                    # if one range works, wavelength is feasible
                    if range_ok:
                        feasible_wavelengths.append((w, slot_range))
                        wavelength_ok = True
                        break  # no need to check other ranges

                if wavelength_ok:
                    continue

        if not feasible_wavelengths:
            return None

        # feasible_wavelengths: list of (wavelength, slot_range)

        # 1️⃣ First-Fit
        if policy == "FF":
            # lowest wavelength index
            return min(feasible_wavelengths, key=lambda x: x[0])

        # 2️⃣ Random-Fit
        if policy == "RF":
            return random.choice(feasible_wavelengths)

        # 3️⃣ Best-Fit (min leftover slots)
        if policy == "BF":
            best_choice = None
            best_leftover = float("inf")

            with self.tdm_matrix_lock:
                for w, slot_range in feasible_wavelengths:
                    leftover = 0
                    for link in path_links:
                        free_slots = sum(
                            slot is None
                            for slot in self.tdm_matrix[link][w]
                        )
                        leftover += free_slots - len(slot_range)

                    if leftover < best_leftover:
                        best_leftover = leftover
                        best_choice = (w, slot_range)

            return best_choice

        # 4️⃣ Least-Used
        if policy == "LU":
            return min(
                feasible_wavelengths,
                key=lambda x: sum(
                    slot is not None
                    for link in path_links
                    for slot in self.tdm_matrix[link][x[0]]
                )
            )

        # 5️⃣ Most-Used
        if policy == "MU":
            return max(
                feasible_wavelengths,
                key=lambda x: sum(
                    slot is not None
                    for link in path_links
                    for slot in self.tdm_matrix[link][x[0]]
                )
            )

        raise ValueError(f"Unknown WAVELENGTH_SELECTION_POLICY: {policy}")
        


    def find_wavelength_pairs(self, working_path, protection_path, required_slots):
        """
        Returns a ranked list of feasible (w_working, w_protection, slot_range)
        according to wavelength selection policy.
        """

        policy = self.config.WAVELENGTH_SELECTION_POLICY

        w_links = self._path_to_links(working_path)
        p_links = self._path_to_links(protection_path)

        candidates = []

        with self.tdm_matrix_lock:
            valid_slot_ranges = self.calculated_valid_slot_ranges(required_slots)

            for slot_range in valid_slot_ranges:
                for w_w in range(self.config.NUM_WAVELENGTHS):
                    for w_p in range(self.config.NUM_WAVELENGTHS):

                        ok = True

                        # Check working path
                        for link in w_links:
                            for s in slot_range:
                                if self.tdm_matrix[link][w_w][s] is not None:
                                    ok = False
                                    break
                            if not ok:
                                break

                        if not ok:
                            continue

                        # Check protection path
                        for link in p_links:
                            for s in slot_range:
                                if self.tdm_matrix[link][w_p][s] is not None:
                                    ok = False
                                    break
                            if not ok:
                                break

                        if ok:
                            candidates.append((w_w, w_p, slot_range))

        if not candidates:
            return []

        # ===============================
        # Ranking according to policy
        # ===============================

        if policy == "FF":
            return sorted(candidates, key=lambda x: (x[0], x[1]))

        if policy == "RF":
            random.shuffle(candidates)
            return candidates

        if policy == "LU":
            def load(pair):
                w_w, w_p, _ = pair
                return (
                    sum(slot is not None for l in w_links for slot in self.tdm_matrix[l][w_w]) +
                    sum(slot is not None for l in p_links for slot in self.tdm_matrix[l][w_p])
                )
            return sorted(candidates, key=load)

        if policy == "MU":
            def load(pair):
                w_w, w_p, _ = pair
                return (
                    sum(slot is not None for l in w_links for slot in self.tdm_matrix[l][w_w]) +
                    sum(slot is not None for l in p_links for slot in self.tdm_matrix[l][w_p])
                )
            return sorted(candidates, key=load, reverse=True)

        if policy == "BF":
            def leftover(pair):
                w_w, w_p, slots = pair
                free = 0
                for l in w_links:
                    free += sum(slot is None for slot in self.tdm_matrix[l][w_w])
                for l in p_links:
                    free += sum(slot is None for slot in self.tdm_matrix[l][w_p])
                return free - 2 * len(slots)
            return sorted(candidates, key=leftover)

        raise ValueError(f"Unknown WAVELENGTH_SELECTION_POLICY: {policy}")
    



    
    ###############################################################################################################################################
    def allocate_np(self, route, wavelength, timeslots, request):

        path_links = {
            tuple(sorted((u, v)))
            for u, v in zip(route[:-1], route[1:])
        }

        with self.tdm_matrix_lock:
            for link in path_links:
                for s in timeslots:
                    # Final safety check (should always pass)
                    if self.tdm_matrix[link][wavelength][s] is not None:
                        raise RuntimeError(
                            f"Slot allocation conflict on link {link}, "
                            f"wavelength {wavelength}, slot {s}"
                        )

            # Perform allocation
            last_slot = timeslots[-1]

            for link in path_links:
                for s in timeslots:
                    self.tdm_matrix[link][wavelength][s] = {
                        "request_id": request.request_id,
                        "path_type": "working",          # "working" / "protection"
                        "pair_id": request.pair_id,      # None for NP
                        "is_last_slot": (s == last_slot)
                    }
    
    def allocate_dpp(self, route, wavelength, timeslots, request, path_type):
        path_links = {
            tuple(sorted((u, v)))
            for u, v in zip(route[:-1], route[1:])
        }

        with self.tdm_matrix_lock:
            for link in path_links:
                for s in timeslots:
                    # Final safety check (should always pass)
                    if self.tdm_matrix[link][wavelength][s] is not None:
                        raise RuntimeError(
                            f"Slot allocation conflict on link {link}, "
                            f"wavelength {wavelength}, slot {s}"
                        )
            last_slot = timeslots[-1]

            # Allocation
            for link in path_links:
                for s in timeslots:
                    self.tdm_matrix[link][wavelength][s] = {
                        "request_id": request.request_id,
                        "path_type": path_type,          # "working" / "protection"
                        "pair_id": request.pair_id,      # None for NP
                        "is_last_slot": (s == last_slot)
                    }

    def allocate_spp(self, route, wavelength, timeslots, request, path_type):
        """
        Allocate slots for SPP.
        - Working path: exclusive (must be empty)
        - Protection path: shared (overwrite allowed)
        """

        path_links = {
            tuple(sorted((u, v)))
            for u, v in zip(route[:-1], route[1:])
        }

        last_slot = timeslots[-1]

        with self.tdm_matrix_lock:

            # ============================
            # 1️⃣ Exclusivity check FIRST
            # ============================
            if path_type == "working":
                for link in path_links:
                    for s in timeslots:
                        if self.tdm_matrix[link][wavelength][s] is not None:
                            raise RuntimeError(
                                f"SPP working-slot conflict on {link}, "
                                f"λ={wavelength}, slot={s}"
                            )

            # ============================
            # 2️⃣ Allocation
            # ============================
            for link in path_links:
                for s in timeslots:
                    self.tdm_matrix[link][wavelength][s] = {
                        "request_id": request.request_id,
                        "path_type": path_type,          # "working" / "protection"
                        "is_last_slot": (s == last_slot)
                    }

###############################################################################################################################################
    def allocate_with_NP(self, request_list):
        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        request_blocked = 0
        request_allocated = 0
        
        for request in request_list:
            skr = 0.0
            qber = 1.0

             # 1️⃣ Enumerate all simple paths
            key = tuple(sorted((request.source_node, request.destination_node)))
            paths = self.path_dictionary.get(key,[])
            feasible_paths = []

            # 2️⃣ SKR / QBER feasibility filtering
            for path in paths:
                path_links = {
                    tuple(sorted((u, v)))
                    for u, v in zip(path[:-1], path[1:])
                }
                if path_links & failed_links:
                    continue

                skr, qber = self.path_qber_skr_oxc_links(path_links)
                if qber < 0.11 :
                    if skr/self.config.NUM_SLOTS >= request.secret_key_rate/self.config.MAX_SLOTS:
                        feasible_paths.append(path)
                
            allocated = False

            # 3️⃣ Try routes until exhausted
            while feasible_paths:
                request.alloc = {}
                route = self.find_route(feasible_paths)
                if route is None:
                    break
                route_links = {
                    tuple(sorted((u, v)))
                    for u, v in zip(route[:-1], route[1:])
                }
                skr, qber = self.path_qber_skr_oxc_links(route_links)
                 # Slot calculations
                skr_working, _ = self.path_qber_skr_oxc_links(self._path_to_links(route))

                if skr <= 0:
                    feasible_paths.remove(route)
                    continue
                
                # 4️⃣ Compute required slots
                per_slot_rate = skr_working/self.config.NUM_SLOTS
                required_slots = math.ceil(request.secret_key_rate / per_slot_rate)
                required_slots = max(1, required_slots)

                # 5️⃣ Wavelength + slot selection
                selected  = self.find_wavelength(route, required_slots)
                if selected is not None:
                   
                    wavelength, slot_range = selected

                    # 6️⃣ Allocate atomically
                    request.alloc = {
                        "working_path": route,
                        "working_wavelength": wavelength,
                        "slots_required": len(slot_range),
                        "slot_range": slot_range,
                        "working_skr": skr_working,
                    }

                    self.allocate_np(route, wavelength, slot_range, request)
                    with self.active_requests_lock:
                        self.active_requests[request.request_id] = request
                    if self.config.LOG_PRINT == True:
                        print(
                            f"[ALLOCATED] "
                            f"Req={request.request_id} "
                            f"{request.source_node}->{request.destination_node} | "
                            f"Route={route} | "
                            f"Wavelength={wavelength} | "
                            f"Slots={slot_range} | "
                            f"max_skr_per_slot_route={skr/self.config.NUM_SLOTS:.2f} | "
                            f"route_qber={qber*100:.6f}% | "
                            f"request_skr={request.secret_key_rate:.2f} | " 
                            f"min_skr_per_slot_request={request.secret_key_rate/required_slots:.2f} | "
                        )
                    if self.config.LOG == True:
                        log_line = (
                            f"[ALLOCATED] "
                            f"Req={request.request_id} "
                            f"{request.source_node}->{request.destination_node} | "
                            f"Route={route} | "
                            f"Wavelength={wavelength} | "
                            f"Slots={slot_range} | "
                            f"max_skr_per_slot_route={skr/self.config.NUM_SLOTS:.2f} | "
                            f"route_qber={qber*100:.6f}% | "
                            f"request_skr={request.secret_key_rate:.2f} | "
                            f"min_skr_per_slot_request={request.secret_key_rate/required_slots:.2f}\n"
                        )

                        with self.allocation_log_lock:
                            with open(self.allocation_log_path, "a") as f:
                                f.write(log_line)
                    allocated = True
                    request_allocated += 1
                    # SUCCESS: move to next request
                    break

                # 7️⃣ Route failed due to resource constraints
                feasible_paths.remove(route)

            # 8️⃣ If no route worked → block request
            if not allocated:
                request_blocked += 1
                if self.config.LOG_PRINT == True:
                    print(
                        f"[BLOCKED] "
                        f"Req={request.request_id} "
                        f"{request.source_node}->{request.destination_node} | "
                        f"skr_per_slot_route={skr/self.config.NUM_SLOTS:.2f} | "
                        f"request_skr={request.secret_key_rate:.2f} | " 
                        f"skr_per_slot_request={request.secret_key_rate/self.config.MAX_SLOTS:.2f} | "
                        f"Reason=No feasible route/wavelength/slots"
                    )
                if self.config.LOG == True:
                    log_line = (
                        f"[BLOCKED] "
                        f"Req={request.request_id} "
                        f"{request.source_node}->{request.destination_node} | "
                        f"skr_per_slot_route={skr/self.config.NUM_SLOTS:.2f} | "
                        f"request_skr={request.secret_key_rate:.2f} | "
                        f"skr_per_slot_request={request.secret_key_rate/self.config.MAX_SLOTS:.2f} | "
                        f"Reason=No feasible route/wavelength/slots\n"
                    )

                    with self.allocation_log_lock:
                        with open(self.allocation_log_path, "a") as f:
                            f.write(log_line)
            
        return request_allocated, request_blocked
########################################################################################################################################################################################################
    def allocate_with_DPP(self, request_list):

        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        request_blocked = 0
        request_allocated = 0

        for request in request_list:
            skr_working = 0.0
            skr_protection = 0.0
        
             # 1️⃣ Enumerate all simple paths
            key = tuple(sorted((request.source_node, request.destination_node)))
            pairs = self.link_disjoint_path_pair_dict.get(key, [])
            feasible_pairs = []

            for working_path, protection_path in pairs:
                #print(working_path, protection_path)
                working_links = self._path_to_links(working_path)
                protection_links = self._path_to_links(protection_path)

                if working_links & failed_links or protection_links & failed_links:
                    continue

                skr_working, qber_working = self.path_qber_skr_oxc_links(working_links)
                skr_protection, qber_protection = self.path_qber_skr_oxc_links(protection_links)

                if qber_working < 0.11 and qber_protection < 0.11:
                    if (
                        skr_working / self.config.NUM_SLOTS >= request.secret_key_rate / self.config.MAX_SLOTS and
                        skr_protection / self.config.NUM_SLOTS >= request.secret_key_rate / self.config.MAX_SLOTS
                    ):
                        feasible_pairs.append((working_path, protection_path))
            
            
            allocated = False

            while feasible_pairs:
                request.alloc = {}
                pair = self.find_route_pair(feasible_pairs)
                if pair is None:
                    break
                
                working_path, protection_path = pair


                # Slot calculations
                skr_working, _ = self.path_qber_skr_oxc_links(self._path_to_links(working_path))
                skr_protection, _ = self.path_qber_skr_oxc_links(self._path_to_links(protection_path))

                if skr_working <= 0 or skr_protection <= 0:
                    feasible_pairs.remove(pair)
                    continue

                working_required_slots = max(1, math.ceil(request.secret_key_rate / (skr_working / self.config.NUM_SLOTS)))
                protection_required_slots = max(1, math.ceil(request.secret_key_rate / (skr_protection / self.config.NUM_SLOTS)))

                required_slots = max(working_required_slots, protection_required_slots)


                candidates = self.find_wavelength_pairs(working_path, protection_path, required_slots)

                for working_wavelength, protection_wavelength, slot_range in candidates:

                    # Final safety check 
                    with self.tdm_matrix_lock:
                        conflict = False
                        for link in self._path_to_links(working_path):
                            for s in slot_range:
                                if self.tdm_matrix[link][working_wavelength][s] is not None:
                                    conflict = True
                                    break
                        for link in self._path_to_links(protection_path):
                            for s in slot_range:
                                if self.tdm_matrix[link][protection_wavelength][s] is not None:
                                    conflict = True
                                    break

                    if conflict:
                        continue

                    # Allocate BOTH
                    request.alloc = {
                        "working_path": working_path,
                        "protection_path": protection_path,
                        "working_wavelength": working_wavelength,
                        "protection_wavelength": protection_wavelength,
                        "slots_required": len(slot_range),
                        "slot_range": slot_range,
                        "working_skr": skr_working,
                        "protection_skr": skr_protection,
                        "working_active": True,
                        "protection_active": False,
                        "switch_done": False,
                    }

                    self.allocate_dpp(working_path, working_wavelength, slot_range, request, path_type="working")
                    self.allocate_dpp(protection_path, protection_wavelength, slot_range, request, path_type="protection")

                    if self.config.LOG_PRINT == True:
                        print(
                            f"[ALLOCATED] "
                            f"Req={request.request_id} "
                            f"{request.source_node}->{request.destination_node} | "
                            f"Working_route={working_path} | "
                            f"Protection_route={protection_path} | "
                            f"Woking_Wavelength={working_wavelength} | "
                            f"Protection_Wavelength={protection_wavelength} | "
                            f"Slots={slot_range} | "
                            f"Working_max_skr_per_slot_route={skr_working/self.config.NUM_SLOTS:.2f} | "
                            f"Proteciton_max_skr_per_slot_route={skr_protection/self.config.NUM_SLOTS:.2f} | "
                            f"Working_route_qber={qber_working*100:.6f}% | "
                            f"Proteciton_route_qber={qber_protection*100:.6f}% | "
                            f"request_skr={request.secret_key_rate:.2f} | " 
                            f"min_skr_per_slot_request={request.secret_key_rate/required_slots:.2f} | "
                        )
                    if self.config.LOG == True:
                        log_line = (
                           f"[ALLOCATED] "
                            f"Req={request.request_id} "
                            f"{request.source_node}->{request.destination_node} | "
                            f"Working_route={working_path} | "
                            f"Protection_route={protection_path} | "
                            f"Woking_Wavelength={working_wavelength} | "
                            f"Protection_Wavelength={protection_wavelength} | "
                            f"Slots={slot_range} | "
                            f"Working_max_skr_per_slot_route={skr_working/self.config.NUM_SLOTS:.2f} | "
                            f"Proteciton_max_skr_per_slot_route={skr_protection/self.config.NUM_SLOTS:.2f} | "
                            f"Working_route_qber={qber_working*100:.6f}% | "
                            f"Protecitonroute_qber={qber_protection*100:.6f}% | "
                            f"request_skr={request.secret_key_rate:.2f} | " 
                            f"min_skr_per_slot_request={request.secret_key_rate/required_slots:.2f} | "
                        )

                        with self.allocation_log_lock:
                            with open(self.allocation_log_path, "a") as f:
                                f.write(log_line)
                    with self.active_requests_lock:
                        self.active_requests[request.request_id] = request
                    allocated = True
                    request_allocated += 1
                    # SUCCESS: move to next request
                    break
                if allocated == True:
                    break

                if allocated == False :
                    feasible_pairs.remove(pair)
            
            if not allocated:
                request_blocked += 1
                if self.config.LOG_PRINT == True:
                    print(
                        f"[BLOCKED] "
                        f"Req={request.request_id} "
                        f"{request.source_node}->{request.destination_node} | "
                        f"Working_max_skr_per_slot_route={skr_working/self.config.NUM_SLOTS:.2f} | "
                        f"Proteciton_max_skr_per_slot_route={skr_protection/self.config.NUM_SLOTS:.2f} | "
                        f"request_skr={request.secret_key_rate:.2f} | " 
                        f"skr_per_slot_request={request.secret_key_rate/self.config.MAX_SLOTS:.2f} | "
                        f"Reason=No feasible route/wavelength/slots"
                    )
                if self.config.LOG == True:
                    log_line = (
                        f"[BLOCKED] "
                        f"Req={request.request_id} "
                        f"{request.source_node}->{request.destination_node} | "
                        f"Working_max_skr_per_slot_route={skr_working/self.config.NUM_SLOTS:.2f} | "
                        f"Proteciton_max_skr_per_slot_route={skr_protection/self.config.NUM_SLOTS:.2f} | "
                        f"request_skr={request.secret_key_rate:.2f} | "
                        f"skr_per_slot_request={request.secret_key_rate/self.config.MAX_SLOTS:.2f} | "
                        f"Reason=No feasible route/wavelength/slots\n"
                    )

                    with self.allocation_log_lock:
                        with open(self.allocation_log_path, "a") as f:
                            f.write(log_line)
                

        return request_allocated, request_blocked
        
################################################################################################################################################
    # def allocate_with_SPP(self, request_list):

    #     with self.failed_links_lock:
    #         failed_links = set(self.failed_links)

    #     request_allocated = 0
    #     request_blocked = 0

    #     # =========================================================
    #     # 1️⃣ Group by (src, dst)
    #     # =========================================================
    #     sd_groups = {}
    #     for req in request_list:
    #         key = (req.source_node, req.destination_node)
    #         sd_groups.setdefault(key, []).append(req)

    #     # =========================================================
    #     # 2️⃣ Process each group ONCE
    #     # =========================================================
    #     for (src, dst), group in sd_groups.items():

    #         print(f"[SPP] Processing group {src}->{dst}, size={len(group)}")

    #         # Fetch all clean simple paths
    #         key = tuple(sorted((src, dst)))
    #         all_paths = self.path_dictionary.get(key, [])

    #         clean_paths = []
    #         for p in all_paths:
    #             if not (self._path_to_links(p) & failed_links):
    #                 clean_paths.append(p)

    #         # Nothing possible
    #         if not clean_paths:
    #             for r in group:
    #                 print(f"[SPP-BLOCKED] Req={r.request_id} (no paths)")
    #             request_blocked += len(group)
    #             continue

    #         # =====================================================
    #         # PAIR MODE (2 requests at a time)
    #         # =====================================================
    #         i = 0
    #         while i + 1 < len(group):

    #             r1 = group[i]
    #             r2 = group[i + 1]

    #             print(f"[SPP-PAIR-TRY] Req={r1.request_id},{r2.request_id}")

    #             pair_done = False

    #             # Need 3 mutually link-disjoint paths
    #             for p1 in clean_paths:
    #                 L1 = self._path_to_links(p1)

    #                 for p2 in clean_paths:
    #                     if p2 == p1:
    #                         continue
    #                     L2 = self._path_to_links(p2)
    #                     if L1 & L2:
    #                         continue

    #                     for p3 in clean_paths:
    #                         if p3 == p1 or p3 == p2:
    #                             continue
    #                         L3 = self._path_to_links(p3)
    #                         if (L1 & L3) or (L2 & L3):
    #                             continue

    #                         # ---- SKR check ----
    #                         skr1, q1 = self.path_qber_skr_oxc_links(L1)
    #                         skr2, q2 = self.path_qber_skr_oxc_links(L2)
    #                         skrp, qp = self.path_qber_skr_oxc_links(L3)

    #                         if q1 >= 0.11 or q2 >= 0.11 or qp >= 0.11:
    #                             continue

    #                         slots1 = math.ceil(r1.secret_key_rate / (skr1 / self.config.NUM_SLOTS))
    #                         slots2 = math.ceil(r2.secret_key_rate / (skr2 / self.config.NUM_SLOTS))
    #                         req_slots = max(1, slots1, slots2)

    #                         # ---- slot search ----
    #                         valid_ranges = self.calculated_valid_slot_ranges(req_slots)
    #                         chosen = None

    #                         with self.tdm_matrix_lock:
    #                             for sr in valid_ranges:
    #                                 ok = True
    #                                 for p in (p1, p2, p3):
    #                                     for l in self._path_to_links(p):
    #                                         for s in sr:
    #                                             if self.tdm_matrix[l][0][s] is not None:
    #                                                 ok = False
    #                                                 break
    #                                         if not ok:
    #                                             break
    #                                     if not ok:
    #                                         break
    #                                 if ok:
    #                                     chosen = sr
    #                                     break

    #                         if chosen is None:
    #                             continue

    #                         # ---- Allocate working ----
    #                         for req, path, skr in (
    #                             (r1, p1, skr1),
    #                             (r2, p2, skr2),
    #                         ):
    #                             req.alloc = {
    #                                 "working_path": path,
    #                                 "protection_path": p3,
    #                                 "slot_range": chosen,
    #                                 "slots_required": len(chosen),
    #                                 "working_skr": skr,
    #                                 "protection_skr": skrp,
    #                                 "working_active": True,
    #                                 "protection_active": False,
    #                                 "switch_done": False,
    #                             }

    #                             last = chosen[-1]
    #                             with self.tdm_matrix_lock:
    #                                 for l in self._path_to_links(path):
    #                                     for s in chosen:
    #                                         if self.tdm_matrix[l][0][s] is not None:
    #                                             raise RuntimeError("SPP working conflict")
    #                                         self.tdm_matrix[l][0][s] = {
    #                                             "request_id": req.request_id,
    #                                             "path_type": "working",
    #                                             "is_last_slot": (s == last)
    #                                         }

    #                             with self.active_requests_lock:
    #                                 self.active_requests[req.request_id] = req

    #                         # ---- Allocate shared protection ----
    #                         with self.tdm_matrix_lock:
    #                             for l in self._path_to_links(p3):
    #                                 for s in chosen:
    #                                     self.tdm_matrix[l][0][s] = {
    #                                         "request_id": -1,
    #                                         "path_type": "protection",
    #                                         "is_last_slot": False
    #                                     }

    #                         print(f"[SPP-PAIR-ALLOCATED] Req={r1.request_id},{r2.request_id}")
    #                         request_allocated += 2
    #                         pair_done = True
    #                         break

    #                     if pair_done:
    #                         break
    #                 if pair_done:
    #                     break

    #             if pair_done:
    #                 i += 2
    #             else:
    #                 print(f"[SPP-PAIR-FAILED → SINGLE] Req={r1.request_id},{r2.request_id}")
    #                 break   # exit PAIR mode permanently

    #         # =====================================================
    #         # SINGLE FALLBACK (DPP-style, NO retry)
    #         # =====================================================
    #         for req in group[i:]:
    #             allocated = False

    #             for p in clean_paths:
    #                 L = self._path_to_links(p)
    #                 skr, q = self.path_qber_skr_oxc_links(L)
    #                 if q >= 0.11 or skr <= 0:
    #                     continue

    #                 slots = math.ceil(req.secret_key_rate / (skr / self.config.NUM_SLOTS))
    #                 slots = max(1, slots)

    #                 valid_ranges = self.calculated_valid_slot_ranges(slots)

    #                 with self.tdm_matrix_lock:
    #                     for sr in valid_ranges:
    #                         ok = True
    #                         for l in L:
    #                             for s in sr:
    #                                 if self.tdm_matrix[l][0][s] is not None:
    #                                     ok = False
    #                                     break
    #                             if not ok:
    #                                 break
    #                         if ok:
    #                             last = sr[-1]
    #                             for l in L:
    #                                 for s in sr:
    #                                     self.tdm_matrix[l][0][s] = {
    #                                         "request_id": req.request_id,
    #                                         "path_type": "working",
    #                                         "is_last_slot": (s == last)
    #                                     }

    #                             req.alloc = {
    #                                 "working_path": p,
    #                                 "protection_path": None,
    #                                 "slot_range": sr,
    #                                 "slots_required": len(sr),
    #                                 "working_skr": skr,
    #                                 "protection_skr": 0.0,
    #                                 "working_active": True,
    #                                 "protection_active": False,
    #                                 "switch_done": False,
    #                             }

    #                             with self.active_requests_lock:
    #                                 self.active_requests[req.request_id] = req

    #                             print(f"[SPP-SINGLE-ALLOCATED] Req={req.request_id}")
    #                             request_allocated += 1
    #                             allocated = True
    #                             break

    #                 if allocated:
    #                     break

    #             if not allocated:
    #                 print(f"[SPP-BLOCKED] Req={req.request_id}")
    #                 request_blocked += 1

    #     return request_allocated, request_blocked
########################################################################################################################################################################################################
# =========================================================
# ===================== SPP MAIN ==========================
# =========================================================

    def allocate_with_SPP(self, request_list):

        with self.failed_links_lock:
            failed_links = set(self.failed_links)

        request_allocated = 0
        request_blocked = 0

        # 1️⃣ Group by (src, dst)
        sd_groups = {}
        for req in request_list:
            key = (req.source_node, req.destination_node)
            sd_groups.setdefault(key, []).append(req)

        # 2️⃣ Process each group
        for (src, dst), group in sd_groups.items():

            print(f"[SPP] Processing group {src}->{dst}, size={len(group)}")

            group = list(group)
            used = set()

            # 3️⃣ Pair SPP first
            for i in range(0, len(group) - 1):
                if i in used or (i + 1) in used:
                    continue

                req1 = group[i]
                req2 = group[i + 1]

                if self._try_spp_pair(req1, req2, failed_links):
                    request_allocated += 2
                    used.add(i)
                    used.add(i + 1)

            # 4️⃣ Single fallback
            for i, req in enumerate(group):
                if i in used:
                    continue

                if self._try_spp_single(req, failed_links):
                    request_allocated += 1
                else:
                    request_blocked += 1

        return request_allocated, request_blocked


    # =========================================================
    # ===================== SPP PAIR ==========================
    # =========================================================

    def _try_spp_pair(self, req1, req2, failed_links):

        key = tuple(sorted((req1.source_node, req1.destination_node)))
        pairs = self.link_disjoint_path_pair_dict.get(key, [])

        for wp1, wp2 in [(p[0], p[1]) for p in pairs]:

            L1 = self._path_to_links(wp1)
            L2 = self._path_to_links(wp2)

            # Failure + disjoint check
            if L1 & failed_links or L2 & failed_links:
                continue
            if L1 & L2:
                continue

            skr1, q1 = self.path_qber_skr_oxc_links(L1)
            skr2, q2 = self.path_qber_skr_oxc_links(L2)

            if q1 >= 0.11 or q2 >= 0.11 or skr1 <= 0 or skr2 <= 0:
                continue

            # Allocate working independently (FF)
            slots1 = max(1, math.ceil(req1.secret_key_rate / (skr1 / self.config.NUM_SLOTS)))
            slots2 = max(1, math.ceil(req2.secret_key_rate / (skr2 / self.config.NUM_SLOTS)))

            sel1 = self.find_wavelength(wp1, slots1)
            if sel1 is None:
                continue

            sel2 = self.find_wavelength(wp2, slots2)
            if sel2 is None:
                continue

            w1, range1 = sel1
            w2, range2 = sel2

            if not range1 or not range2:
                continue

            # Compute union window
            start = min(range1[0], range2[0])
            end   = max(range1[-1], range2[-1])

            if end < start:
                continue

            protection_range = list(range(start, end + 1))
            if not protection_range:
                continue

            # Find protection path
            for pp in self.path_dictionary.get(key, []):

                Lp = self._path_to_links(pp)

                if Lp & failed_links:
                    continue
                if Lp & L1 or Lp & L2:
                    continue

                skr_p, q_p = self.path_qber_skr_oxc_links(Lp)
                if q_p >= 0.11 or skr_p <= 0:
                    continue

                for w_p in range(self.config.NUM_WAVELENGTHS):

                    conflict = False
                    with self.tdm_matrix_lock:
                        for link in Lp:
                            for s in protection_range:
                                if self.tdm_matrix[link][w_p][s] is not None:
                                    conflict = True
                                    break
                            if conflict:
                                break

                    if conflict:
                        continue

                    # Commit working first
                    self._commit_working(req1, wp1, skr1, w1, range1)
                    self._commit_working(req2, wp2, skr2, w2, range2)

                    # Commit protection for BOTH
                    self._commit_protection(req1, pp, skr_p, w_p, protection_range)
                    self._commit_protection(req2, pp, skr_p, w_p, protection_range)

                    return True

        return False


    # =========================================================
    # ===================== SPP SINGLE ========================
    # =========================================================

    def _try_spp_single(self, req, failed_links):

        key = tuple(sorted((req.source_node, req.destination_node)))
        pairs = self.link_disjoint_path_pair_dict.get(key, [])

        for wp, pp in pairs:

            Lw = self._path_to_links(wp)
            Lp = self._path_to_links(pp)

            if Lw & failed_links or Lp & failed_links:
                continue
            if Lw & Lp:
                continue

            skr_w, q_w = self.path_qber_skr_oxc_links(Lw)
            skr_p, q_p = self.path_qber_skr_oxc_links(Lp)

            if q_w >= 0.11 or q_p >= 0.11 or skr_w <= 0 or skr_p <= 0:
                continue

            slots = max(1, math.ceil(req.secret_key_rate / (skr_w / self.config.NUM_SLOTS)))

            sel = self.find_wavelength(wp, slots)
            if sel is None:
                continue

            w_w, slot_range = sel
            if not slot_range:
                continue

            for w_p in range(self.config.NUM_WAVELENGTHS):

                conflict = False
                with self.tdm_matrix_lock:
                    for link in Lp:
                        for s in slot_range:
                            if self.tdm_matrix[link][w_p][s] is not None:
                                conflict = True
                                break
                        if conflict:
                            break

                if conflict:
                    continue

                self._commit_working(req, wp, skr_w, w_w, slot_range)
                self._commit_protection(req, pp, skr_p, w_p, slot_range)

                return True

        return False


    # =========================================================
    # ===================== COMMIT WORKING ====================
    # =========================================================

    def _commit_working(self, req, wp, skr, w, slot_range):

        req.alloc = {
            "working_path": wp,
            "protection_path": None,
            "wavelength": w,
            "slot_range": slot_range,
            "slots_required": len(slot_range),
            "working_skr": skr,
            "protection_skr": 0.0,
            "working_active": True,
            "protection_active": False,
            "switch_done": False,
        }

        last = slot_range[-1]

        with self.tdm_matrix_lock:
            for link in self._path_to_links(wp):
                for s in slot_range:
                    self.tdm_matrix[link][w][s] = {
                        "request_id": req.request_id,
                        "path_type": "working",
                        "is_last_slot": (s == last)
                    }

        with self.active_requests_lock:
            self.active_requests[req.request_id] = req


    # =========================================================
    # ===================== COMMIT PROTECTION =================
    # =========================================================

    def _commit_protection(self, req, pp, skr, w, slot_range):

        if not slot_range:
            return

        req.alloc["protection_path"] = pp
        req.alloc["protection_skr"] = skr

        last = slot_range[-1]

        with self.tdm_matrix_lock:
            for link in self._path_to_links(pp):
                for s in slot_range:
                    self.tdm_matrix[link][w][s] = {
                        "request_id": -1,
                        "path_type": "protection",
                        "is_last_slot": (s == last)
                    }

####################################################################################################################################################
    
####################################################################################################################################################
    def allocate_with_TSKRA_SPP(self, request_list):
        pass
    
    def run(self):
        self.allocation_log_path = f"./log/allocation_{self.config.ALLOCATION_STRATEGY}_{self.config.ROUTING_POLICY}_{self.config.WAVELENGTH_SELECTION_POLICY}.log"
        self.allocation_log_lock = threading.Lock()

        os.makedirs(os.path.dirname(self.allocation_log_path), exist_ok=True)
        open(self.allocation_log_path, "w").close()

        self.csv_path = f"./metrics_allocator/allocator_metrics_raw_{self.config.ALLOCATION_STRATEGY}_{self.config.ROUTING_POLICY}_{self.config.WAVELENGTH_SELECTION_POLICY}.csv"
        self.csv_lock = threading.Lock()

        with open(self.csv_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "traffic_load",
                "counter",
                "num_of_reqeust",
                "allocated",
                "blocked"
        ])

        while not self.stop_event.is_set():

            if not self.request_allocation_event_start.wait(timeout=0.5):
                continue

            if self.stop_event.is_set():
                break


            # Fetching the number of request from initial queue to allocate
            request_list = self.fetch_requests_to_allocate()
              
            if self.config.ALLOCATION_STRATEGY == "NP":
                allocated, blocked  = self.allocate_with_NP(request_list)
            
            if self.config.ALLOCATION_STRATEGY == "DPP":
                allocated, blocked  = self.allocate_with_DPP(request_list)
            
            if self.config.ALLOCATION_STRATEGY == "SPP":
                allocated, blocked  = self.allocate_with_SPP(request_list)
            
            if self.config.ALLOCATION_STRATEGY == "TSKRA_SPP":
                pass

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
                        len(request_list),
                        allocated,
                        blocked
                    ])

            #print(f"Request Blocked = {request_blocked}")
            self.request_allocation_event_start.clear()
            self.request_allocation_event_end.set()