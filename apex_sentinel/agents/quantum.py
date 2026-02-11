import logging
import json
from typing import Optional, Dict, Any, List
from pydantic import BaseModel

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings

# Qiskit imports
try:
    from qiskit import QuantumCircuit, transpile
    from qiskit_aer import AerSimulator
    QISKIT_AVAILABLE = True
except ImportError:
    QISKIT_AVAILABLE = False

logger = logging.getLogger(__name__)

class QuantumState(BaseModel):
    target: str
    crypto_inventory: List[str] = []
    vulnerabilities: List[Dict[str, Any]] = []
    simulation_result: Optional[Dict[str, Any]] = None
    recommendations: Optional[str] = None
    next_action: Optional[str] = None

def get_llm():
    if settings.claude_api_key:
        return ChatAnthropic(
            api_key=settings.claude_api_key, 
            model=settings.claude_model, 
            temperature=0
        )
    elif settings.openrouter_api_key:
        return ChatOpenAI(
            openai_api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
            model=settings.openrouter_model,
            temperature=0
        )
    else:
        raise ValueError("No LLM API key configured. Please set CLAUDE_API_KEY or OPENROUTER_API_KEY.")

async def quantum_agent(target: str) -> Dict[str, Any]:
    """
    Quantum agent workflow:
    1. Inventory cryptographic assets (Simulated)
    2. Assess quantum threat
    3. Simulate Shor's algorithm (Educational)
    4. Recommend Post-Quantum Cryptography (PQC)
    """
    
    async def inventory_node(state: QuantumState):
        logger.info(f"Inventorying crypto assets for {state.target}...")
        # In a real scenario, this would parse SSL/TLS handshakes or code.
        # For simulation, we assume common vulnerable standards found on legacy systems.
        inventory = ["RSA-2048", "ECC-256", "AES-128", "SHA-256"]
        return {"crypto_inventory": inventory, "next_action": "assess"}

    async def assess_node(state: QuantumState):
        logger.info("Assessing quantum vulnerabilities...")
        vulns = []
        for algo in state.crypto_inventory:
            if "RSA" in algo or "ECC" in algo:
                vulns.append({
                    "algorithm": algo,
                    "status": "CRITICAL",
                    "threat": "Shor's Algorithm (Factorization/Discrete Log)",
                    "time_to_break": "Minutes on Cryptographically Relevant Quantum Computer (CRQC)"
                })
            elif "AES" in algo:
                bit_len = int(algo.split("-")[1])
                if bit_len < 256:
                    vulns.append({
                        "algorithm": algo,
                        "status": "WEAKENED",
                        "threat": "Grover's Algorithm (Search)",
                        "mitigation": "Upgrade to AES-256"
                    })
        return {"vulnerabilities": vulns, "next_action": "simulate"}

    async def simulate_node(state: QuantumState):
        logger.info("Simulating quantum attack...")
        if not QISKIT_AVAILABLE:
            return {"simulation_result": {"error": "Qiskit not installed"}, "next_action": "recommend"}
            
        # Educational simulation: Create a simple quantum circuit
        # representing a component of quantum processing (Entanglement)
        # Real Shor's algorithm requires too many qubits for simulation of large numbers
        
        try:
            # Create a Bell state to demonstrate quantum entanglement
            qc = QuantumCircuit(2)
            qc.h(0)      # Hadamard gate on qubit 0
            qc.cx(0, 1)  # CNOT gate on qubit 1 controlled by 0
            qc.measure_all()
            
            simulator = AerSimulator()
            compiled_circuit = transpile(qc, simulator)
            job = simulator.run(compiled_circuit, shots=1024)
            result = job.result()
            counts = result.get_counts(compiled_circuit)
            
            sim_data = {
                "circuit": "Bell State (Entanglement Demonstration)",
                "qubits": 2,
                "shots": 1024,
                "results": counts,
                "message": "Quantum circuit executed successfully. This demonstrates the superposition and entanglement principles used in Shor's algorithm to break RSA."
            }
            return {"simulation_result": sim_data, "next_action": "recommend"}
        except Exception as e:
            logger.error(f"Qiskit simulation failed: {e}")
            return {"simulation_result": {"error": str(e)}, "next_action": "recommend"}

    async def recommend_node(state: QuantumState):
        logger.info("Generating PQC recommendations...")
        llm = get_llm()
        
        vulns_text = json.dumps(state.vulnerabilities, indent=2)
        
        prompt = f"""
        You are a Post-Quantum Cryptography (PQC) expert.
        Based on these identified vulnerabilities for {state.target}:
        
        {vulns_text}
        
        Recommend specific NIST-standardized PQC algorithms (e.g., ML-KEM/Kyber, ML-DSA/Dilithium) to replace the vulnerable ones.
        Explain the migration strategy briefly.
        """
        
        try:
            response = await llm.ainvoke([HumanMessage(content=prompt)])
            return {"recommendations": response.content, "next_action": "done"}
        except Exception as e:
            return {"recommendations": f"Error: {str(e)}", "next_action": "done"}

    # Build graph
    workflow = StateGraph(QuantumState)
    workflow.add_node("inventory", inventory_node)
    workflow.add_node("assess", assess_node)
    workflow.add_node("simulate", simulate_node)
    workflow.add_node("recommend", recommend_node)
    
    def router(state):
        return state.next_action

    workflow.add_conditional_edges(
        "inventory",
        router,
        {"assess": "assess", "done": END}
    )
    workflow.add_conditional_edges(
        "assess",
        router,
        {"simulate": "simulate", "done": END}
    )
    workflow.add_conditional_edges(
        "simulate",
        router,
        {"recommend": "recommend", "done": END}
    )
    workflow.add_edge("recommend", END)
    
    workflow.set_entry_point("inventory")
    app = workflow.compile()
    
    final_state = await app.ainvoke({"target": target})
    return final_state
