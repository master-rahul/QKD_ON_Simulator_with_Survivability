# src/core/sdn/SDN.py

import math
import os
import json
import threading
import networkx as nx
from itertools import islice

import matplotlib.pyplot as plt
import numpy as np
from rich.console import Console
from rich.table import Table


from collections import deque

from core.sdn.generator.RequestGenerator import RequestGenerator
from core.sdn.allocator.RequestAllocator import RequestAllocator
from core.sdn.processor.SlotProcessor import SlotProcessor

class SDN:
    def __init__(self, config, COUNTER, COUNTER_LOCK, TRAFFIC_LOAD, TRAFFIC_LOAD_LOCK, FAILED_LINKS, FAILED_LINKS_LOCK, STOP_EVENT):
        self.config = config

        # Simulation Attributes
        self.COUNTER = COUNTER
        self.COUNTER_LOCK = COUNTER_LOCK
        self.TRAFFIC_LOAD = TRAFFIC_LOAD
        self.TRAFFIC_LOAD_LOCK = TRAFFIC_LOAD_LOCK
        self.stop_event = STOP_EVENT
        
        # Topology Attributes
        self.nodes = self.config.NODES                                # Nodes in SDN
        self.links = self.config.LINKS                                # Links in SDN
        self.link_weights = self.config.LINK_WEIGHTS                  # Links Length/Distance
       
        # Survivability Mechanism
        self.ALLOCATION_STRATEGY = self.config.ALLOCATION_STRATEGY    # Strategy to Allocate Request DPP, DLP, SPP, SLP
        
        # Topology Resources
        self.num_wavelengths = self.config.NUM_WAVELENGTHS            # No. of wavlength per link
        self.num_slots = self.config.NUM_SLOTS                        # No. of Slots in each Wavelength

        # Shared Resources
        self.global_slot = [0]                                       # Holds the Global Slot of SDN  (Shared Resource)                                  
        self.global_slot_lock = threading.Lock()                      # Lock for shared resources Global_Slot
        self.initial_request_queue = deque()                          # Queue for Storing the Request (Shared Resource)        
        self.initial_request_queue_lock = threading.Lock()            # Lock for shared resources Request_Queue
        self.link_failed_request_queue = deque()   
        self.link_failed_request_queue_lock = threading.Lock()  
        self.failed_links = FAILED_LINKS
        self.failed_links_lock = FAILED_LINKS_LOCK 

        self.active_requests = {}
        self.active_requests_lock = threading.Lock()
        
        self.request_insert_event_start = threading.Event()           # Event for Starting the Reqeust Insertion              
        self.request_insert_event_end = threading.Event()             # Event for Ending the Request Insertion
        self.request_allocate_event_start = threading.Event()         # Event for Starting the Request Allocation
        self.request_allocate_event_end = threading.Event()           # Event for Ending the Request Allocation
        self.slot_process_event_start = threading.Event()             # Event for Starting the Slot Processing
        self.slot_process_event_end = threading.Event()               # Event for Ending the Slot Processing
        
        self.network = nx.Graph()                                     # Initialize the network graph
        self._build_network()                                         # Building the network, adding Nodes and Links
        
        self.path_dictionary = self._compute_all_paths()              # Dictionary for All Simple Paths
        self.sorted_path_dictionary = self._sorted_paths_by_weight()
        self.link_disjoint_path_dictionary = self._link_disjoint_paths()
        self.link_disjoint_sorted_path_dictionary = self._link_disjoint_sorted_paths()
        self.save_link_disjoint_pairs(
            pair_dict=self.build_link_disjoint_pair_dictionary(),
            filename="./paths/link_disjoint_pairs.json"
        )
        self.link_disjoint_path_pair_dict = self.load_link_disjoint_pairs()
        

        self.unique_links = {tuple(sorted(edge)) for edge in self.network.edges()}    # Create set of unique, sorted links (undirected)                         
        self.unique_links_lock = threading.Lock()
        self.tdm_matrix = { link: [[None for _ in range(self.num_slots)] for _ in range(self.num_wavelengths)] for link in self.unique_links}  # Holds allocated request for quantum key exchanges
        self.tdm_matrix_lock = threading.Lock()                       # Lock for shared resources TDM_Matrix

        self.path_dict = self.precompute_all_simple_paths()
        self.save_paths()

        self.request_generator = RequestGenerator(self.config,
                                            self.initial_request_queue, 
                                            self.initial_request_queue_lock, 
                                            self.request_insert_event_start, 
                                            self.request_insert_event_end,
                                            self.global_slot,
                                            self.global_slot_lock, 
                                            self.COUNTER,
                                            self.COUNTER_LOCK,
                                            self.TRAFFIC_LOAD, 
                                            self.TRAFFIC_LOAD_LOCK,
                                            self.stop_event)
        
        self.request_allocator = RequestAllocator(self.config,
                                                  self.network,
                                                  self.global_slot, 
                                                  self.global_slot_lock, 
                                                  self.COUNTER,
                                                  self.COUNTER_LOCK,
                                                  self.TRAFFIC_LOAD, 
                                                  self.TRAFFIC_LOAD_LOCK,
                                                  self.initial_request_queue, 
                                                  self.initial_request_queue_lock,
                                                  self.active_requests,
                                                  self.active_requests_lock,
                                                  self.link_failed_request_queue,
                                                  self.link_failed_request_queue_lock,
                                                  self.tdm_matrix, 
                                                  self.tdm_matrix_lock, 
                                                  self.request_allocate_event_start,
                                                  self.request_allocate_event_end,
                                                  self.links, 
                                                  self.failed_links,
                                                  self.failed_links_lock, 
                                                  self.path_dictionary,
                                                  self.link_disjoint_path_dictionary,
                                                  self.link_disjoint_sorted_path_dictionary,
                                                  self.sorted_path_dictionary,
                                                  self.link_disjoint_path_pair_dict,
                                                  self.stop_event)
        
        self.slot_processor = SlotProcessor(self.config,
                                            self.global_slot,
                                            self.global_slot_lock,
                                            self.COUNTER,
                                            self.COUNTER_LOCK,
                                            self.TRAFFIC_LOAD, 
                                            self.TRAFFIC_LOAD_LOCK,
                                            self.tdm_matrix,
                                            self.tdm_matrix_lock,
                                            self.links,
                                            self.failed_links,
                                            self.failed_links_lock,
                                            self.active_requests,
                                            self.active_requests_lock,
                                            self.unique_links,
                                            self.unique_links_lock,
                                            self.slot_process_event_start,  # ← threading.Event
                                            self.slot_process_event_end,    # ← threading.Event
                                            self.initial_request_queue,             # ← optional queue parameter
                                            self.initial_request_queue_lock,         # ← optional queue lock parameter
                                            self.link_failed_request_queue,
                                            self.link_failed_request_queue_lock,
                                            self.stop_event)
    
    def _build_network(self):
        """Adds nodes and weighted edges to the network graph."""
        self.network.add_nodes_from(self.nodes)

        for link in self.links:
            weight = self.link_weights[link]
            self.network.add_edge(link[0], link[1], weight=weight)

    def _compute_all_paths(self):
        """Computes and stores all simple paths between every node pair in the network.
            Returns:
                dict: {(src, dst): [ [path1], [path2], ... ]}
         """
        path_dict = {}
        for src in self.nodes:
            for dst in self.nodes:
                if src != dst:
                    try:
                        # Sort key so (A, B) and (B, A) are treated the same
                        key = tuple(sorted((src, dst)))
                        if key not in path_dict:
                            
                            #paths = list(nx.all_simple_paths(self.network, source=src, target=dst))
                            cutoff = self.config.MAX_HOPS   # e.g. 6
                            if self.config.ALLOCATION_STRATEGY == "NP":
                                paths = list(nx.all_simple_paths(self.network, source=src, target=dst, cutoff=cutoff))
                            if self.config.ALLOCATION_STRATEGY == "DPP" :
                                paths = list(islice(
                                    nx.shortest_simple_paths(self.network, source=src, target=dst, weight="weight"),
                                    self.config.MAX_PATHS_PER_PAIR
                                ))
                            if self.config.ALLOCATION_STRATEGY == "SPP" or  self.config.ALLOCATION_STRATEGY == "TSKRA_SPP" :
                                paths = list(islice(
                                    nx.shortest_simple_paths(self.network, source=src, target=dst, weight="weight"),
                                    self.config.MAX_PATHS_PER_PAIR
                                ))
                            path_dict[key] = paths
                    except nx.NetworkXNoPath as e:
                        print(f"Exception@ComputeAllPath: {e}")
                        continue
        return path_dict
    
    def display_network(self):
        """Visualizes and saves the network graph with weights."""
        pos = nx.spring_layout(self.network, seed=190)  # Positioning for consistent layout
        plt.figure(figsize=(10, 10))
        nx.draw_networkx_nodes(self.network, pos, node_size=1500, node_color="lightblue")
        nx.draw_networkx_edges(self.network, pos, edge_color="gray")        
        if self.config.nodes:
            node_labels = {node: f"{self.config.nodes.get(node, node)}--[{node}]" for node in self.network.nodes()}
            nx.draw_networkx_labels(self.network, pos, labels=node_labels, font_size=10, font_weight="bold")
        else:
            nx.draw_networkx_labels(self.network, pos, font_size=10, font_weight="bold")
        weights = nx.get_edge_attributes(self.network, "weight")
        edge_labels = {edge: f"{w} km" for edge, w in weights.items()}
        nx.draw_networkx_edge_labels(self.network, pos, edge_labels=edge_labels, font_size=9)

        plt.axis("off")
        plt.tight_layout()
        plt.savefig(f"network.png", dpi=300)
        plt.close()

        pos = nx.spring_layout(self.network, seed=190)  # Positioning for consistent layout
        plt.figure(figsize=(10, 10))
        nx.draw_networkx_nodes(self.network, pos, node_size=1500, node_color="lightblue")
        nx.draw_networkx_edges(self.network, pos, edge_color="gray")        
        if self.config.nodes:
            node_labels = {node: f"{node}" for node in self.network.nodes()}
            nx.draw_networkx_labels(self.network, pos, labels=node_labels, font_size=10, font_weight="bold")
        else:
            nx.draw_networkx_labels(self.network, pos, font_size=10, font_weight="bold")
        weights = nx.get_edge_attributes(self.network, "weight")
        edge_labels = {edge: f"{w} km" for edge, w in weights.items()}
        nx.draw_networkx_edge_labels(self.network, pos, edge_labels=edge_labels, font_size=9)

        plt.axis("off")
        plt.tight_layout()
        plt.savefig(f"network_node.png", dpi=300)
        plt.close()

    def save_network(self):
        """Visualizes and saves the network graph with fixed node positions
        suitable for publication-quality figures.
        """

        # Fixed coordinates for a 9-node MAN topology (0–8)
        pos = {
            0: (-3, 3),
            1: (3, 2),
            2: (3, 3),
            3: (3, -0.5),
            4: (1.25, -1),
            5: (0, 2.5),
            6: (-1.5, -1),
            7: (-3, 0),
            8: (-2.5, 1.5)   # central node
        }

        plt.figure(figsize=(10, 10))

        nx.draw_networkx_nodes(
            self.network,
            pos,
            node_size=3000,
            node_color="lightblue",
            edgecolors="black"
        )

        nx.draw_networkx_edges(
            self.network,
            pos,
            width=2,
            edge_color="gray"
        )

        # Node labels
        nx.draw_networkx_labels(
            self.network,
            pos,
            labels={node: f"{node}" for node in self.network.nodes()},
            font_size=24,
            font_weight="bold"
        )

        # Edge labels (link length in km)
        weights = nx.get_edge_attributes(self.network, "weight")
        edge_labels = {edge: f"{w} km" for edge, w in weights.items()}

        nx.draw_networkx_edge_labels(
            self.network,
            pos,
            edge_labels=edge_labels,
            font_size=21
        )

        plt.axis("off")
        plt.tight_layout()
        plt.savefig("topology.pdf")  # use PDF for LaTeX
        plt.close()
    
    def display_paths_between_nodes(self, source, destination, path_dictionary_type):
        """
        Displays all available paths between the given source and destination.
        Assumes self.path_dict[(source, destination)] contains the list of paths.
        """
        try :
            key = tuple(sorted((source, destination)))
            match path_dictionary_type:
                case "sorted_link_disjoint":
                    dictionary = self.link_disjoint_sorted_path_dictionary
                case "link_disjoint":
                    dictionary = self.link_disjoint_path_dictionary
                case "sorted":
                    dictionary = self.sorted_path_dictionary
                case _:
                    dictionary = self.path_dictionary
            if key not in dictionary:
                print(f"No paths found between {source} and {destination}.")
                return

            paths = dictionary[key]
            if not paths:
                print(f"No available paths between {source} and {destination}.")
                return

            print(f"\nAvailable {path_dictionary_type} paths from {source} to {destination}:")
            for i, path in enumerate(paths, 1):
                hop_length = len(path) - 1
                weight = self.compute_path_weight(path)
                path_links = {
                    tuple(sorted((u, v)))
                    for u, v in zip(path[:-1], path[1:])
                }
                skr, qber = self.path_qber_skr_oxc_links(path_links)
                prefix = (
                    f"Path {i:3} (hops={hop_length:2.1f}, weight={weight:5.1f}, skr={skr:8.2f}, qber={qber*100:6.4f}%) :"
                )
                print(f"{prefix:<65} {' -> '.join(map(str, path))}")
        except Exception as e:
            print(f"Exception@DisplayPaths: {e}")
    
    def compute_path_weight(self, path):
        total_weight = 0
        for u, v in zip(path[:-1], path[1:]):
            total_weight += self.network[u][v]["weight"]  # adjust if needed
        return total_weight
    
    def precompute_all_simple_paths(self, cutoff=None):
        """
        Returns dict {(s, d): [path1, path2, ...]}
        cutoff = max hops (strongly recommended)
        """
        path_dict = {}

        for s in self.network.nodes:
            for d in self.network.nodes:
                if s == d:
                    continue

                paths = list(
                    nx.all_simple_paths(
                        self.network,
                        source=s,
                        target=d,
                        cutoff=cutoff   # VERY IMPORTANT
                    )
                )

                if paths:
                    path_dict[f"{s}-{d}"] = paths

        return path_dict
    def save_link_disjoint_pairs(self, pair_dict, filename=None):
        if filename is None:
            filename = "./paths/link_disjoint_pairs.json"

        os.makedirs(os.path.dirname(filename), exist_ok=True)

        serializable = {
            f"{s}-{d}": pairs
            for (s, d), pairs in pair_dict.items()
        }

        with open(filename, "w") as f:
            json.dump(serializable, f, indent=2)

    def build_link_disjoint_pair_dictionary(self):
        """
        Build all link-disjoint path pairs for each (src, dst).
        Pure topology. No SKR. No slots.
        """
        pair_dict = {}

        for (src, dst), paths in self.path_dictionary.items():
            pairs = []

            link_sets = []
            for path in paths:
                links = {
                    tuple(sorted((u, v)))
                    for u, v in zip(path[:-1], path[1:])
                }
                link_sets.append(links)

            n = len(paths)
            for i in range(n):
                for j in range(i + 1, n):
                    if link_sets[i].isdisjoint(link_sets[j]):
                        pairs.append((paths[i], paths[j]))

            if pairs:
                pair_dict[(src, dst)] = pairs

        return pair_dict

    def load_link_disjoint_pairs(self, filename="./paths/link_disjoint_pairs.json"):

        with open(filename, "r") as f:
            raw = json.load(f)

        pair_dict = {}
        for key, pairs in raw.items():
            s, d = map(int, key.split("-"))
            pair_dict[(s, d)] = [
                (tuple(p1), tuple(p2)) for p1, p2 in pairs
            ]

        return pair_dict

    def save_paths(self, filename="./paths/all_simple_paths.json"):
        # Ensure directory exists
        os.makedirs(os.path.dirname(filename), exist_ok=True)

        # Overwrite file every run
        with open(filename, "w") as f:
            json.dump(self.path_dict, f, indent=2)
    
    def _sorted_paths_by_weight(self):

        def calculate_path_weight(path):
            total = 0.0
            for u, v in zip(path[:-1], path[1:]):
                if not self.network.has_edge(u, v):
                    raise ValueError(f"Invalid edge in path: {u} -> {v}")
                total += self.network[u][v]["weight"]
            return total

        sorted_path_dictionary = {}
        for pair, paths in self.path_dictionary.items():
            sorted_path_dictionary[pair] = sorted(paths, key=calculate_path_weight)

        return sorted_path_dictionary
    
    def _link_disjoint_paths(self):
        """
        Returns greedy link-disjoint paths for each (src, dst) pair
        in an UNDIRECTED graph.
        """
        disjoint_paths_dict = {}

        for pair, paths in self.path_dictionary.items():
            used_links = set()
            disjoint_paths = []

            # Optional but strongly recommended: prefer shorter paths
            paths = sorted(paths, key=lambda p: len(p))

            for path in paths:
                # Canonical (undirected) edges
                path_links = {
                    tuple(sorted((path[i], path[i + 1])))
                    for i in range(len(path) - 1)
                }

                if path_links.isdisjoint(used_links):
                    disjoint_paths.append(path)
                    used_links.update(path_links)

            disjoint_paths_dict[pair] = disjoint_paths

        return disjoint_paths_dict
    
    def _link_disjoint_sorted_paths(self):
        """
        For each (src, dst), return greedy link-disjoint paths
        sorted by total path weight (ascending) in an UNDIRECTED graph.
        """
        sorted_disjoint_paths_dict = {}

        for pair, paths in self.path_dictionary.items():

            # Step 1: compute total weight for each path
            path_weight_list = []
            for path in paths:
                total_weight = 0
                valid = True

                for u, v in zip(path[:-1], path[1:]):
                    try:
                        total_weight += self.network[u][v]["weight"]
                    except KeyError:
                        valid = False
                        break

                if valid:
                    path_weight_list.append((path, total_weight))

            # Step 2: sort paths by total weight (lighter first)
            path_weight_list.sort(key=lambda x: x[1])

            # Step 3: greedy link-disjoint selection (UNDIRECTED)
            used_links = set()
            disjoint_paths = []

            for path, weight in path_weight_list:
                path_links = {
                    tuple(sorted((u, v)))
                    for u, v in zip(path[:-1], path[1:])
                }

                if path_links.isdisjoint(used_links):
                    disjoint_paths.append(path)
                    used_links.update(path_links)

            sorted_disjoint_paths_dict[pair] = disjoint_paths

        return sorted_disjoint_paths_dict
    
    #############################################################################################################################################
    def print_tdm_matrix_box_console(self):
        """Prints the TDM matrix with request_id inside colored boxes (compact view)."""
        console = Console()
        with self.tdm_matrix_lock:
            console.print("\n[bold underline]Time Division Multiplexing (TDM) Matrix[/]\n")
            for link in sorted(self.tdm_matrix.keys()):
                console.print(f"[bold]Link {link}[/]")
                for w in range(self.num_wavelengths):
                    # Build table: one row with fixed small cells
                    table = Table(show_header=False, show_lines=False, box=None, pad_edge=False, collapse_padding=True)
                    for _ in self.tdm_matrix[link][w]:
                        table.add_column(no_wrap=True, justify="center", min_width=6)

                    row = []
                    for slot in self.tdm_matrix[link][w]:
                        if slot is None:
                            row.append("[white on black]    [/]")
                        elif slot.initial_request_completed:
                            row.append(f"[white on blue]{str(slot.request_id)[:6]:^6}[/]")
                        else:
                            row.append(f"[white on orange]{str(slot.request_id)[:6]:^6}[/]")
                    table.add_row(*row)
                    console.print(f"λ{w}:")
                    console.print(table)

    def print_tdm_matrix_box_text(self):
        """Print TDM matrix with colored fixed-width cells (ANSI only)."""

        # ANSI color codes
        BG_GREY   = "\033[47m"
        BG_BLACK  = "\033[40m"
        RESET     = "\033[0m"

        CELL_WIDTH = 6

        with self.tdm_matrix_lock:
            print("\nTime Division Multiplexing (TDM) Matrix\n")

            for link in sorted(self.tdm_matrix.keys()):
                # Single-link SKR/QBER
                skr, qber = self.path_qber_skr_oxc_links({tuple(sorted(link))})

                header = (
                    f"Link {link} | "
                    f"SKR={skr:8.2f}bps | "
                    f"QBER={qber*100:6.3f}%"
                )
                print(header)
                print("-" * len(header))

                for w in range(self.num_wavelengths):
                    row_cells = []

                    for slot in self.tdm_matrix[link][w]:
                        if slot is None:
                            cell = f"{BG_GREY}{'':^{CELL_WIDTH}}{RESET}"
                        else:
                            rid = str(slot.request_id)[:CELL_WIDTH]
                            cell = f"{BG_BLACK}{rid:^{CELL_WIDTH}}{RESET}"

                        row_cells.append(cell)

                    print(f"λ{w:02d}: " + " ".join(row_cells))

                #print()  # blank line between links

    # def print_tdm_matrix_box(self):
    #     """Print TDM matrix (NP, DPP, SPP compatible)."""

    #     # ANSI color codes
    #     BG_GREY    = "\033[47m"
    #     BG_BLUE    = "\033[44m"   # working path
    #     BG_MAGENTA = "\033[45m"   # protection path
    #     BG_ORANGE = "\033[48;5;208m"
    #     BG_BLACK   = "\033[40m"
    #     RESET      = "\033[0m"

    #     CELL_WIDTH = 6

    #     with self.tdm_matrix_lock:
    #         print("\nTime Division Multiplexing (TDM) Matrix\n")

    #         for link in sorted(self.tdm_matrix.keys()):
    #             u, v = link
    #             header = f"Link ({u:2d},{v:2d}) | "

    #             for w in range(self.num_wavelengths):
    #                 row_cells = []

    #                 for slot in self.tdm_matrix[link][w]:

    #                     # ---------------- EMPTY SLOT ----------------
    #                     if slot is None:
    #                         cell = f"{BG_GREY}{'':^{CELL_WIDTH}}{RESET}"

    #                     # ---------------- NP: Request object ----------------
    #                     elif hasattr(slot, "request_id"):
    #                         rid = str(slot.request_id)[:CELL_WIDTH]
    #                         cell = f"{BG_BLACK}{rid:^{CELL_WIDTH}}{RESET}"

    #                     # ---------------- DPP / SPP: dict ----------------
    #                     elif isinstance(slot, dict):
    #                         rid = str(slot["request_id"])[:3]
    #                         ptype = slot.get("path_type", "W")[0].upper()  # W / P
    #                         #last  = "*" if slot.get("is_last_slot", False) else ""
    #                         last = ""
    #                         label = f"{ptype}{rid}{last}".ljust(CELL_WIDTH)

    #                         bg = BG_BLUE if ptype == "W" else BG_ORANGE
    #                         cell = f"{bg}{label}{RESET}"

    #                     # ---------------- SAFETY FALLBACK ----------------
    #                     else:
    #                         cell = f"{BG_GREY}{'???':^{CELL_WIDTH}}{RESET}"

    #                     row_cells.append(cell)

    #                 print(header + f"λ{w:02d}: " + "|".join(row_cells))


    def print_tdm_matrix_box(self):
        """Print TDM matrix with DPP switching + failed link visualization."""

        # ANSI color codes
        BG_GREY     = "\033[47m"          # empty
        BG_BLACK    = "\033[40m"          # NP
        BG_BLUE     = "\033[44m"          # working
        BG_ORANGE   = "\033[48;5;208m"    # protection reserved
        BG_MAGENTA  = "\033[45m"          # protection active
        BG_RED      = "\033[41m"          # failed link
        RESET       = "\033[0m"

        CELL_WIDTH = 6

        with self.tdm_matrix_lock, self.failed_links_lock, self.active_requests_lock:
            print("\nTime Division Multiplexing (TDM) Matrix\n")

            for link in sorted(self.tdm_matrix.keys()):
                u, v = link
                failed = link in self.failed_links

                # ---------- Link header ----------
                header = f"Link ({u:2d},{v:2d}) | "
                

                #print(header)

                for w in range(self.num_wavelengths):
                    row_cells = []

                    for s_idx, slot in enumerate(self.tdm_matrix[link][w]):
                        

                        # =============== EMPTY =================
                        if slot is None:
                            if failed:
                                cell = f"{BG_BLACK}{'':^{CELL_WIDTH}}{RESET}"
                            else:
                                cell = f"{BG_GREY}{'':^{CELL_WIDTH}}{RESET}"

                        # =============== NP ====================
                        elif hasattr(slot, "request_id"):
                            rid = str(slot.request_id)[:CELL_WIDTH]
                            if failed :
                                cell = f"{BG_BLACK}{rid:^{CELL_WIDTH}}{RESET}"
                            else :
                                cell = f"{BG_BLACK}{rid:^{CELL_WIDTH}}{RESET}"


                        # =============== DPP / SPP =============
                        elif isinstance(slot, dict):
                            rid = str(slot["request_id"])[:3]
                            ptype = slot.get("path_type", "working")  # "working" / "protection"

                            req = self.active_requests.get(slot["request_id"])

                            # Decide star strictly from ACTIVE path
                            star = ""
                            if req:
                                if ptype == "working" and req.alloc.get("working_active", False):
                                    star = "*"
                                elif ptype == "protection" and req.alloc.get("protection_active", False):
                                    star = "*"

                            label = f"{ptype[0].upper()}{rid}{star}".ljust(CELL_WIDTH)

                            # Color selection

                            if ptype == "working":
                                bg = BG_BLUE
                            else:
                                bg = BG_ORANGE

                            # Switched protection (active) → magenta
                            if req and req.alloc.get("switch_done", False) and ptype == "protection":
                                bg = BG_MAGENTA                           
                                
                            if failed:
                                cell = f"{BG_BLACK}{label}{RESET}"
                            else:
                                cell = f"{bg}{label}{RESET}"

                        # =============== SAFETY ================
                        else:
                            cell = f"{BG_GREY}{'???':^{CELL_WIDTH}}{RESET}"

                        with self.global_slot_lock:
                            if s_idx == self.global_slot[0]:
                                cell = f"{BG_BLACK}{'':^{CELL_WIDTH}}{RESET}"

                        row_cells.append(cell)

                    print( header+f" λ{w:02d}: " + "|".join(row_cells))

                #print("")  # spacing between links
##################################################################################################################################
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