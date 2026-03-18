# src/core/simulator/simulation.py

import time
import os
import json
import threading
import random
import pandas as pd

from pathlib import Path

from core.sdn.SDN import SDN
from config.configuration import Configuration
#from config.configuration import Configuration

def print_all_path_list(sdn_instance):
    all_path_list = sdn_instance._compute_all_paths()
    for key, values in all_path_list.items():
        for value in values:
            print(f"{key} : {value}")

def display_path_between_nodes(sdn_instance, source, destination):
    #sdn_instance.display_paths_between_nodes(source, destination, "sorted")
    sdn_instance.display_paths_between_nodes(source, destination, "link_disjoint")
    sdn_instance.display_paths_between_nodes(source, destination, "sorted_link_disjoint")

##########################################################################################################################################
#METRICS
def aggregate_slot_process_metrics(input_csv, output_csv, warmup_counter=0):
    """
    Aggregate slot-wise metrics into traffic-load-wise averages.

    Warm-up is discarded based on request_counter (not slot index).

    Output CSV columns:
        traffic_load, slot_utilization, wavelength_utilization
    """

    df = pd.read_csv(input_csv)

    # Remove warm-up period based on request counter
    if warmup_counter > 0:
        df = df[df["counter"] >= warmup_counter]

    # Aggregate by traffic load
    summary = (
        df
        .groupby("traffic_load", as_index=False)
        .agg(
            slot_utilization=("slot_utilization", "mean"),
            wavelength_utilization=("wavelength_utilization", "mean"),
            failed_request = ("failed_request", "mean")
        )
    )

    # Write output
    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output_csv, index=False)

    return summary

def aggregate_allocate_process_metrics(input_csv, output_csv, warmup_counter=0):
    """
    Aggregate slot-wise metrics into traffic-load-wise averages.

    Warm-up is discarded based on request_counter (not slot index).

    Output CSV columns:
        traffic_load, allocated, blocked
    """

    df = pd.read_csv(input_csv)

    # Remove warm-up period based on request counter
    if warmup_counter > 0:
        df = df[df["counter"] >= warmup_counter]

    # Aggregate by traffic load
    summary = (
        df
        .groupby("traffic_load", as_index=False)
        .agg(
            allocated=("allocated", "mean"),
            blocked=("blocked", "mean"),
        )
    )

    # Write output
    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output_csv, index=False)

    return summary
#######################################################################################################################################################################################

def run_simulation(config):
    random.seed(42)
    print(f"Simulation Start : {time.ctime(time.time())}")
    #################################################################################################################################################
    #Initializations
    
    COUNTER = [0]
    COUNTER_LOCK = threading.Lock()

    TRAFFIC_LOAD = [config.ERLANG_START]
    TRAFFIC_LOAD_LOCK = threading.Lock()

    CURRENT_CYCLE = [0]
    CURRENT_CYCLE_LOCK = threading.Lock()

    FAILED_LINKS = []
    FAILED_LINKS_LOCK = threading.Lock()

    STOP_EVENT = threading.Event()   

    sdn_instance = SDN(config, COUNTER, COUNTER_LOCK, TRAFFIC_LOAD, TRAFFIC_LOAD_LOCK, FAILED_LINKS, FAILED_LINKS_LOCK, STOP_EVENT)
    sdn_instance.display_network()
    sdn_instance.save_network()
    # return
    # sdn_instance.precompute_all_simple_paths()
    # sdn_instance.save_paths()

    #print_all_path_list(sdn_instance)
    display_path_between_nodes(sdn_instance, 2, 4)
    #link_disjoint_pair_dict = sdn_instance.build_link_disjoint_pair_dictionary()
    #############################################
    
    # STARTING THREADS
    sdn_instance.request_generator.start()
    sdn_instance.request_allocator.start()
    sdn_instance.slot_processor.start()

    while True:
        
        with COUNTER_LOCK:
            COUNTER[0] += 1
            current_t = COUNTER[0]


        ############################################ LINK FAILURE ###########################################################
        # Failure injection: ONLY if no active failure
        if current_t % 20 == 0:
            with FAILED_LINKS_LOCK:
                if not FAILED_LINKS:  # <--- key line
                    u, v, _ = random.choice(config.EDGES)
                    failed_link = tuple(sorted((u, v)))
                    FAILED_LINKS.append(failed_link)

                    config.FAILURE_TIME_IN_SLOT = random.uniform(
                        0.0,
                        config.SLOT_DURATION_SEC
                    )

                    if config.LOG_PRINT:
                        print(
                            f"[FAILURE] Link failed: {failed_link}, "
                            f"failure_time={config.FAILURE_TIME_IN_SLOT:.3e}s"
                        )

        # Recovery
        elif current_t % 27 == 0:
            with FAILED_LINKS_LOCK:
                if FAILED_LINKS:
                    FAILED_LINKS.clear()

                    if config.LOG_PRINT:
                        print("[RECOVERY] All failed links cleared")
        # -----------------------------------------------------------REQUEST INSERTION------------------------------------------------------------
        sdn_instance.request_insert_event_start.set()
        sdn_instance.request_insert_event_end.wait()
        sdn_instance.request_insert_event_end.clear()
    
        # -----------------------------------------------------------REQUEST ALLOCATION-----------------------------------------------------------
        sdn_instance.request_allocate_event_start.set()
        sdn_instance.request_allocate_event_end.wait()
        sdn_instance.request_allocate_event_end.clear()

        # -----------------------------------------------------------SLOT PROCESSING-------------------------------------------------------------
        sdn_instance.slot_process_event_start.set()
        sdn_instance.slot_process_event_end.wait()
        sdn_instance.slot_process_event_end.clear()
        
        with COUNTER_LOCK:
            if COUNTER[0] % config.NUM_SLOTS == 0 and COUNTER[0] != 0: 
                with TRAFFIC_LOAD_LOCK:
                    print("*"*100)
                    print(f"TRAFFIC LOAD : {TRAFFIC_LOAD[0]}")
                    print("*"*100)
                    TRAFFIC_LOAD[0] += config.ERLANG_COUNTER
                    if TRAFFIC_LOAD[0] > config.MAX_ERLANG:
                        break
        sdn_instance.print_tdm_matrix_box()
        #break
        
     # ================= CLEAN SHUTDOWN =================

    STOP_EVENT.set()
     # Unblock threads stuck in wait()
    sdn_instance.request_insert_event_start.set()
    sdn_instance.request_allocate_event_start.set()
    sdn_instance.slot_process_event_start.set()

    # Join threads
    sdn_instance.request_generator.join()
    sdn_instance.request_allocator.join()
    sdn_instance.slot_processor.join()
    
    aggregate_allocate_process_metrics(f"./metrics_allocator/allocator_metrics_raw_{config.ALLOCATION_STRATEGY}_{config.ROUTING_POLICY}_{config.WAVELENGTH_SELECTION_POLICY}.csv", f"./metrics_allocator/allocator_metrics_{config.ALLOCATION_STRATEGY}_{config.ROUTING_POLICY}_{config.WAVELENGTH_SELECTION_POLICY}.csv", 0)
    aggregate_slot_process_metrics(f"./metrics_slot/slot_metrics_raw_{config.ALLOCATION_STRATEGY}_{config.ROUTING_POLICY}_{config.WAVELENGTH_SELECTION_POLICY}.csv", f"./metrics_slot/slot_metrics_{config.ALLOCATION_STRATEGY}_{config.ROUTING_POLICY}_{config.WAVELENGTH_SELECTION_POLICY}.csv", 0)

    #################################################################################################################################################
    print(f"Simulation End : {time.ctime(time.time())}")