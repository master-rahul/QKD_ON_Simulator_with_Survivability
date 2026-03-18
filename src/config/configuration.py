# Network Topology 

from math import ceil

class Configuration:
    
     ########################## MAN-DELHI  ############################
    NODES = list(range(9))
    TOPOLOGY = "MAN DELHI"
    nodes = {
        0: "Central Secretariat",
        1: "Ministry of Defence",
        2: "Supreme Court",
        3: "NIC HQ",
        4: "Press Info Bureau (PIB)",
        5: "RBI Delhi Office",
        6: "Rashtrapati Bhawan",
        7: "Parliament House",
        8: "DRDO Headquarter"
    }
    EDGES = [(0, 1, 1), (0, 2, 4), (0, 3, 4),(0, 4, 1), (0, 5, 1), (0, 7, 1), (1, 3, 4), (1, 4, 1.5), (1, 5, 1.5), (1, 6, 1), (1, 8, 1), (2, 4, 2.5), (2, 5, 3), (2, 6, 4.5), (2, 7, 4), (2, 8, 4), (3, 5, 5), (3, 6, 5),(4, 6, 2), (4, 8, 2), (6, 7, 1.5), (7, 8, 1.5) ]
    LINKS_WITH_WEIGHTS = [(0, 1, 1), (0, 2, 4), (0, 3, 4),(0, 4, 1), (0, 5, 1), (0, 7, 1), (1, 3, 4), (1, 4, 1.5), (1, 5, 1.5), (1, 6, 1), (1, 8, 1), (2, 4, 2.5), (2, 5, 3), (2, 6, 4.5), (2, 7, 4), (2, 8, 4), (3, 5, 5), (3, 6, 5),(4, 6, 2), (4, 8, 2), (6, 7, 1.5), (7, 8, 1.5) ]
    

    ########################## NFSNET ############################
    # NODES = list(range(14))
    # TOPOLOGY = "NFSNET"
    # nodes= {
    #     0: "Seattle",
    #     1: "San Diego",
    #     2: "Salt Lake City",
    #     3: "Houston",
    #     4: "Lincoln",
    #     5: "Chicago",
    #     6: "Ann Arbor",
    #     7: "Sunnyvale",
    #     8: "Palo Alto",
    #     9: "Madison",
    #     10: "Atlanta",
    #     11: "College Park",
    #     12: "Princeton",
    #     13: "Pittsburgh"
    # }
    # EDGES = [
    # (0,1,10.50), (0,2,15.00), (0,7,24.00),
    # (1,2,6.00), (1,3,7.50),
    # (2,5,18.00),
    # (3,4,6.00), (3,10,19.50),
    # (4,5,12.00), (4,6,6.00),
    # (5,9,10.50), (5,13,18.00),
    # (6,7,7.50), (6,9,13.50),
    # (7,8,7.50),
    # (8,9,7.50), (8,11,3.00), (8,12,3.00),
    # (10,11,6.00), (10,12,7.50),
    # (11,13,3.00),
    # (12,13,1.50)
    # ]
    # LINKS_WITH_WEIGHTS = [
    # (0,1,10.50), (0,2,15.00), (0,7,24.00),
    # (1,2,6.00), (1,3,7.50),
    # (2,5,18.00),
    # (3,4,6.00), (3,10,19.50),
    # (4,5,12.00), (4,6,6.00),
    # (5,9,10.50), (5,13,18.00),
    # (6,7,7.50), (6,9,13.50),
    # (7,8,7.50),
    # (8,9,7.50), (8,11,3.00), (8,12,3.00),
    # (10,11,6.00), (10,12,7.50),
    # (11,13,3.00),
    # (12,13,1.50)
    # ]
    ##################################### UBN24 #####################################################
    # NODES = list(range(24))
    # TOPOLOGY = "UBN24"
    # nodes = {
    #     0:  "New York",
    #     1:  "Boston",
    #     2:  "Washington DC",
    #     3:  "Richmond",
    #     4:  "Raleigh",
    #     5:  "Cleveland",
    #     6:  "Columbus",
    #     7:  "Indianapolis",
    #     8:  "Chicago",
    #     9:  "Detroit",
    #     10: "St. Louis",
    #     11: "Cincinnati",
    #     12: "Pittsburgh",
    #     13: "Buffalo",
    #     14: "Kansas City",
    #     15: "Denver",
    #     16: "Minneapolis",
    #     17: "Omaha",
    #     18: "Salt Lake City",
    #     19: "Las Vegas",
    #     20: "Phoenix",
    #     21: "Albuquerque",
    #     22: "El Paso",
    #     23: "San Antonio"
    # }
    # EDGES =[
    #          (0,1,8.00), (0,5,10.00),                        #  0
	# 		(1,2,11.00), (1,5,9.50),                        #  1
	# 		(2,3,2.50),(2,4,11.00),(2,6,10.00),               #  2
	# 		(3,4,8.00), (3,6,8.50),                         #  3
	# 		(4,7,12.00),                                   #  4
	# 		(5,6,10.00), (5,8,12.00),(5,10,19.00),            #  5
	# 		(6,7,11.50), (6,8,10.00),                       #  6
	# 		(7,9,9.00),                                    #  7
	# 		(8,9,10.00),(8,10,14.00),(8,11,10.00),           #  8
 	# 		 (9,12,9.50),(9,13,8.50),                        #  9
	# 		(10,11,9.00), (10,14,13.00),(10,18,26.00),        # 10
	# 		(11,12,9.00),(11,15,10.00),                      # 11
	# 		(12,13,6.50),(12,16,1.10),                       # 12
	# 		 (13,17,12.00),                                # 13
	# 		 (14,15,6.00),(14,19,13.00),                    # 14
	# 		 (15,18,10.00),(15,20,10.00),(15,21,8.00),       # 15
	# 		 (16,17,8.00),(16,21,8.50),(16,22,10.00),        # 16
	# 		 (17,23,9.00),                                 # 17
	# 		 (18,19,12.00),                                # 18
	# 		 (19,20,7.00),                                 # 19
	# 		 (20,21,3.00),                                 # 20
	# 		 (21,22,6.00),                                 # 21
	# 		 (22,23,9.00)   
    # ]
    # LINKS_WITH_WEIGHTS = [
    #          (0,1,8.00), (0,5,10.00),                        #  0
	# 		(1,2,11.00), (1,5,9.50),                        #  1
	# 		(2,3,2.50),(2,4,11.00),(2,6,10.00),               #  2
	# 		(3,4,8.00), (3,6,8.50),                         #  3
	# 		(4,7,12.00),                                   #  4
	# 		(5,6,10.00), (5,8,12.00),(5,10,19.00),            #  5
	# 		(6,7,11.50), (6,8,10.00),                       #  6
	# 		(7,9,9.00),                                    #  7
	# 		(8,9,10.00),(8,10,14.00),(8,11,10.00),           #  8
 	# 		 (9,12,9.50),(9,13,8.50),                        #  9
	# 		(10,11,9.00), (10,14,13.00),(10,18,26.00),        # 10
	# 		(11,12,9.00),(11,15,10.00),                      # 11
	# 		(12,13,6.50),(12,16,1.10),                       # 12
	# 		 (13,17,12.00),                                # 13
	# 		 (14,15,6.00),(14,19,13.00),                    # 14
	# 		 (15,18,10.00),(15,20,10.00),(15,21,8.00),       # 15
	# 		 (16,17,8.00),(16,21,8.50),(16,22,10.00),        # 16
	# 		 (17,23,9.00),                                 # 17
	# 		 (18,19,12.00),                                # 18
	# 		 (19,20,7.00),                                 # 19
	# 		 (20,21,3.00),                                 # 20
	# 		 (21,22,6.00),                                 # 21
	# 		 (22,23,9.00)  
    # ]

    #########################################################################################################

    ######################################## RAILTEL ###############################################
    # NODES = list(range(14))
    # TOPOLOGY = "RAILTEL"

    # nodes = {
    #     0:  "New Delhi",
    #     1:  "Mumbai",
    #     2:  "Kolkata",
    #     3:  "Chennai",
    #     4:  "Bengaluru",
    #     5:  "Hyderabad",
    #     6:  "Nagpur",
    #     7:  "Bhopal",
    #     8:  "Ahmedabad",
    #     9:  "Jaipur",
    #     10: "Patna",
    #     11: "Guwahati",
    #     12: "Bhubaneswar",
    #     13: "Vijayawada"
    # }
    # EDGES = [
    #     # ---- Core metro ring ----
    #     (0, 1, 14.0),   # Delhi – Mumbai
    #     (1, 3, 18.0),   # Mumbai – Chennai
    #     (3, 2, 16.0),   # Chennai – Kolkata
    #     (2, 0, 15.0),   # Kolkata – Delhi

    #     # ---- Central corridor ----
    #     (0, 6, 10.0),   # Delhi – Nagpur
    #     (6, 1, 11.0),   # Nagpur – Mumbai
    #     (6, 5, 7.5),    # Nagpur – Hyderabad
    #     (5, 4, 6.5),    # Hyderabad – Bengaluru
    #     (4, 3, 7.0),    # Bengaluru – Chennai

    #     # ---- Northern & western rail branches ----
    #     (0, 9, 6.0),    # Delhi – Jaipur
    #     (9, 8, 7.5),    # Jaipur – Ahmedabad
    #     (8, 1, 6.5),    # Ahmedabad – Mumbai

    #     # ---- Eastern & north-east corridor ----
    #     (2, 10, 6.5),   # Kolkata – Patna
    #     (10, 11, 9.0),  # Patna – Guwahati

    #     # ---- East coast corridor ----
    #     (2, 12, 6.0),   # Kolkata – Bhubaneswar
    #     (12, 13, 5.5),  # Bhubaneswar – Vijayawada
    #     (13, 3, 7.0)    # Vijayawada – Chennai
    # ]
    # LINKS_WITH_WEIGHTS = [
    #     # ---- Core metro ring ----
    #     (0, 1, 14.0),   # Delhi – Mumbai
    #     (1, 3, 18.0),   # Mumbai – Chennai
    #     (3, 2, 16.0),   # Chennai – Kolkata
    #     (2, 0, 15.0),   # Kolkata – Delhi

    #     # ---- Central corridor ----
    #     (0, 6, 10.0),   # Delhi – Nagpur
    #     (6, 1, 11.0),   # Nagpur – Mumbai
    #     (6, 5, 7.5),    # Nagpur – Hyderabad
    #     (5, 4, 6.5),    # Hyderabad – Bengaluru
    #     (4, 3, 7.0),    # Bengaluru – Chennai

    #     # ---- Northern & western rail branches ----
    #     (0, 9, 6.0),    # Delhi – Jaipur
    #     (9, 8, 7.5),    # Jaipur – Ahmedabad
    #     (8, 1, 6.5),    # Ahmedabad – Mumbai

    #     # ---- Eastern & north-east corridor ----
    #     (2, 10, 6.5),   # Kolkata – Patna
    #     (10, 11, 9.0),  # Patna – Guwahati

    #     # ---- East coast corridor ----
    #     (2, 12, 6.0),   # Kolkata – Bhubaneswar
    #     (12, 13, 5.5),  # Bhubaneswar – Vijayawada
    #     (13, 3, 7.0)    # Vijayawada – Chennai
    # ]

    EDGES_DICT = {tuple(sorted((u,v))): d for u,v,d in LINKS_WITH_WEIGHTS}
    LINKS = [tuple(sorted((u,v))) for u, v, _ in LINKS_WITH_WEIGHTS]
    LINK_WEIGHTS = {tuple(sorted((u,v))): w for u, v, w in LINKS_WITH_WEIGHTS}
    

    # Hardware Settings 
    MEAN_PHOTON_COUNT = 0.5
    RECIEVER_DETECTION_EFFICIENY = 0.045
    DARK_COUNT_PER_PULSE = 1e-6
    MISALIGNMENT_ERROR = 0.033
    BACKGROUND_ERROR = 0.5
    ERROR_CORRECTION_INEFFICIENCY = 1.22
    SIFTING_FACTOR = 0.5
    LOSS_IN_FIBER_PER_KM = 0.2             
    TRASMISSION_PULSE_RATE = 10e6  
    PROPAGATION_DELAY = 400e-9
    OXC_LOSS = 1.5

    
    # Simulation Settings
    MAX_CYCLES = 1
    NUM_SLOTS = 30
    NUM_WAVELENGTHS = 8
    CURRENT_CYCLE = [0]
    MIX_WEIGHTS = [0.25, 0.25, 0.25, 0.25]
    #ROUTING_ALGORITHMS = ["RFR","MDR", "MHR", "LAR", "MIX"] #Random Feasible Routing (RFR), Minimum-Distance Routing (MDR), Minimum-Hop Routing (MHR), Load-Aware Routing (LAR) ← your real contribution, If LAR is good, it should beat the mix. That’s expected.
    ROUTING_ALGORITHMS =["RFR"]
    ROUTING_POLICY = "MIX"
    WAVELENGTH_SELECTION_ALGORITHMS = ["FF", "RF", "BF", "LU", "MU"]
    WAVELENGTH_SELECTION_POLICY = "FF"

    # Request Related
    ALLOCATION_STRATEGY = "DPP"
    NUM_REQUEST = 50000
    MIN_SLOTS = 1
    MAX_SLOTS = 10
    MIN_ACCEPTABLE_INITIAL_DELAY = 2
    MAX_ACCEPTABLE_INITIAL_DELAY = 5
    SECRET_KEY_RATES = [2000, 1500, 3000, 3500, 1250, 1750, 1900, 3900, 2100, 4000, 2700, 3800, 4200]
    HOLDING_SLOTS = max(1, ceil((MIN_SLOTS + MAX_SLOTS)/16))

    # Traffic load
    CURRENT_ERLANG = 20
    ERLANG_COUNTER  = 10
    ERLANG_START = 20
    MAX_ERLANG = 100

    # Request rate
    LAMBDA = 0

    PROTECTION_SCHEME = ["DPP"]
    #PROTECTION_SCHEME = ["NP", "DPP", "SPP", "TSKRA_SPP"]
#####################################################
    LOG_PRINT = True
    LOG = True


##############################################
#PATHS
    MAX_HOPS = 10
    MAX_PATHS_PER_PAIR = 100

################################################
    #PROTECTION SWITCHING
    SLOT_DURATION_SEC = 1/NUM_SLOTS
    FAILURE_TIME_IN_SLOT = 0.0
    PROPAGATION_DELAY_PER_KM = 20e-6     # seconds per km
    NODE_PROCESSING_TIME  = 100e-6       # seconds per node
