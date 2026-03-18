########################################
# Author : Rahul Verma, IIT Indore     #
# Email : master.rahulverma@gmail.com  #
# Creation Date : 30th December 2025      #
########################################

# main.py

import time
from core.simulator.simulation import run_simulation
from config.configuration import Configuration

if __name__ == "__main__": 
    config = Configuration()
    for allocation_policy in config.PROTECTION_SCHEME :
        config.ALLOCATION_STRATEGY = allocation_policy
        for routing_policy in config.ROUTING_ALGORITHMS:
            config.ROUTING_POLICY=routing_policy
            run_simulation(config)
        
        
    
    
