# APEX SENTINEL - Multi-Agent Orchestration System

A fully functional, production-ready penetration testing platform with intelligent multi-agent orchestration, sophisticated task delegation, and hierarchical workflow management.

## 📋 Table of Contents

- [System Architecture](#system-architecture)
- [Core Components](#core-components)
- [Data Flow & Delegation](#data-flow--delegation)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Usage Examples](#usage-examples)
- [Testing](#testing)
- [Extension Points](#extension-points)

## 🏗️ System Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────┐
│          ORCHESTRATOR (Central Hub)              │
│  Coordinates agents, manages tasks, enforces     │
│  dependencies, and handles execution strategies  │
└──────────────────┬──────────────────────────────┘
         ┌─────────┼─────────┬──────────┐
         ▼         ▼         ▼          ▼
    ┌────────┐ ┌────────┐ ┌─────────┐ ┌──────────┐
    │Explorer│ │Analyzer│ │ Threat  │ │ Reporter │
    │ Agent  │ │ Agent  │ │Assessor │ │  Agent   │
    └────────┘ └────────┘ └─────────┘ └──────────┘
       Phase 1   Phase 2    Phase 3      Phase 4
```

### Workflow Phases

**Phase 1: Network Exploration**
- Agent: `ExplorerAgent`
- Input: Target IP/Domain, Scan Type
- Output: Network scan results with open ports and services
- Scan Types: `quick`, `full`, `aggressive`, `stealth`

**Phase 2: Vulnerability Analysis**
- Agent: `AnalyzerAgent`
- Input: Network scan results from Phase 1
- Output: List of vulnerabilities with CVSS scores
- Depends on: Phase 1

**Phase 3: Threat Assessment**
- Agent: `ThreatAssessorAgent`
- Input: Vulnerability analysis from Phase 2
- Output: Risk scores and threat levels
- Depends on: Phase 2

**Phase 4: Report Generation**
- Agent: `ReporterAgent`
- Input: Analysis and assessment data
- Output: Comprehensive security report
- Depends on: Phase 2 & Phase 3

## 🔧 Core Components

### 1. Orchestrator

**File**: `orchestrator.py`

Central coordination hub that manages all agents and tasks.

```python
from orchestrator import Orchestrator, ExecutionContext, Task

# Create orchestrator
orchestrator = Orchestrator()

# Register agents
for agent in create_default_agents():
    orchestrator.register_agent(agent)

# Submit tasks
task = Task(
    name="Network Scan",
    agent_role=AgentRole.EXPLORER,
    payload={"target": "192.168.1.1", "scan_type": "full"}
)
task_id = await orchestrator.submit_task(task)

# Execute
context = ExecutionContext(target="192.168.1.1", target_type="ip", scan_type="full")
result = await orchestrator.execute(context)
```

**Key Classes**:
- `Orchestrator`: Main orchestration engine
- `TaskQueue`: Priority-based task queue
- `AgentPool`: Agent registration and load balancing
- `TaskDependencyGraph`: Dependency tracking
- `OrchestrationStrategy`: Pluggable execution strategies

### 2. Agent Implementations

**File**: `agents.py`

Four specialized agents for each phase of the assessment:

#### ExplorerAgent
```python
explorer = ExplorerAgent("explorer-001")
result = await explorer.process_task({
    "target": "192.168.1.1",
    "scan_type": "full"
})
# Returns: NetworkScanResult with open ports and services
```

#### AnalyzerAgent
```python
analyzer = AnalyzerAgent("analyzer-001")
result = await analyzer.process_task({
    "scan_data": exploration_results,
    "target": "192.168.1.1"
})
# Returns: AnalysisResult with vulnerability list
```

#### ThreatAssessorAgent
```python
assessor = ThreatAssessorAgent("assessor-001")
result = await assessor.process_task({
    "analysis_data": analysis_results,
    "target": "192.168.1.1"
})
# Returns: ThreatAssessment with risk scores
```

#### ReporterAgent
```python
reporter = ReporterAgent("reporter-001")
result = await reporter.process_task({
    "analysis_data": analysis_results,
    "assessment_data": assessment_results,
    "target": "192.168.1.1",
    "report_format": "json"
})
# Returns: Report in specified format
```

### 3. Workflow Coordinator

**File**: `workflow_coordinator.py`

High-level orchestration of the complete multi-phase workflow.

```python
from workflow_coordinator import WorkflowCoordinator

# Initialize
coordinator = WorkflowCoordinator()
await coordinator.initialize()

# Execute complete scan
result = await coordinator.execute_complete_scan(
    target="192.168.1.1",
    scan_type="full",
    report_format="json"
)
```

## 📊 Data Flow & Delegation

### Task Delegation Pipeline

```
Orchestrator.submit_task()
    ↓
TaskQueue.enqueue()
    ↓
AgentPool.find_available_agent()
    ↓
AgentPool.assign_task()
    ↓
Agent.process_task()
    ├─→ validate_input()
    ├─→ execute_task()
    └─→ return TaskResult
    ↓
TaskQueue.update_task_state()
    ↓
TaskDependencyGraph.mark_completed()
    ↓
Next ready task executes
```

### Dependency Management

Tasks are executed in dependency order:

```python
# Phase 1 → Phase 2 → Phase 3 → Phase 4

task1 = Task(name="Exploration", agent_role=AgentRole.EXPLORER, payload={})

task2 = Task(
    name="Analysis",
    agent_role=AgentRole.ANALYZER,
    dependencies=[task1.id],  # Depends on task1
    payload={}
)

task3 = Task(
    name="Assessment",
    agent_role=AgentRole.THREAT_ASSESSOR,
    dependencies=[task2.id],  # Depends on task2
    payload={}
)

# Execution order guaranteed: task1 → task2 → task3
```

### Execution Strategies

**Sequential Orchestration** (Default)
- Respects dependencies
- Executes one batch at a time
- Best for workflows with strict dependencies

```python
orchestrator.set_strategy(SequentialOrchestrationStrategy())
```

**Parallel Orchestration**
- Executes independent tasks concurrently
- Maximum throughput
- Best for multiple independent scans

```python
orchestrator.set_strategy(ParallelOrchestrationStrategy())
```

## 🚀 Getting Started

### Installation

```bash
# Clone or setup project
cd apex_sentinel

# Install dependencies
pip install -r requirements.txt
```

### Quick Start

```python
import asyncio
from workflow_coordinator import WorkflowCoordinator
import logging

logging.basicConfig(level=logging.INFO)

async def main():
    # Initialize
    coordinator = WorkflowCoordinator()
    await coordinator.initialize()
    
    # Run complete assessment
    result = await coordinator.execute_complete_scan(
        target="192.168.1.1",
        scan_type="full",
        report_format="json"
    )
    
    # Print results
    if result["success"]:
        summary = result["workflow_results"]["summary"]
        print(f"✓ Assessment Complete")
        print(f"  Vulnerabilities: {len(summary['exploration'])}")
        print(f"  Threat Level: {summary['threat_level']}")
    else:
        print(f"✗ Assessment Failed: {result['error']}")

if __name__ == "__main__":
    asyncio.run(main())
```

### Running Individual Phases

```python
# Phase 1: Network Discovery
result = await coordinator.phase_1_exploration(
    target="192.168.1.1",
    scan_type="full"
)

# Phase 2: Vulnerability Analysis
result = await coordinator.phase_2_analysis(
    target="192.168.1.1",
    exploration_data=result["data"]
)

# Phase 3: Threat Assessment
result = await coordinator.phase_3_assessment(
    target="192.168.1.1",
    analysis_data=result["data"]
)

# Phase 4: Report Generation
result = await coordinator.phase_4_reporting(
    target="192.168.1.1",
    analysis_data=analysis_result["data"],
    assessment_data=assessment_result["data"]
)
```

## 📚 API Reference

### Orchestrator

#### `Orchestrator.submit_task(task: Task) → str`
Submit a single task for execution.

```python
task = Task(
    name="Network Scan",
    description="Scan target network",
    agent_role=AgentRole.EXPLORER,
    priority=TaskPriority.HIGH,
    payload={"target": "192.168.1.1"}
)
task_id = await orchestrator.submit_task(task)
```

#### `Orchestrator.execute(context: ExecutionContext) → Dict`
Execute all pending tasks.

```python
context = ExecutionContext(
    target="192.168.1.1",
    target_type="ip",
    scan_type="full"
)
result = await orchestrator.execute(context)
```

#### `Orchestrator.get_system_status() → Dict`
Get current system status.

```python
status = orchestrator.get_system_status()
# Returns: queue size, agent statuses, execution history
```

### Agents

#### `BaseAgent.process_task(task_data: Dict) → Dict`
Process a task with full lifecycle management.

```python
result = await agent.process_task({
    "target": "192.168.1.1",
    "scan_type": "full"
})
# Returns: {success, data/error, agent, timestamp}
```

#### `BaseAgent.get_status() → Dict`
Get agent status.

```python
status = agent.get_status()
# Returns: {agent_id, state, completed_tasks, failed_tasks, queue_size}
```

### WorkflowCoordinator

#### `execute_complete_scan(target, scan_type, report_format) → Dict`
Execute complete 4-phase assessment workflow.

```python
result = await coordinator.execute_complete_scan(
    target="192.168.1.1",
    scan_type="full",
    report_format="json"
)
```

Returns:
```python
{
    "success": bool,
    "workflow_results": {
        "phases": {
            "phase1_exploration": {...},
            "phase2_analysis": {...},
            "phase3_assessment": {...},
            "phase4_reporting": {...}
        },
        "summary": {
            "target": str,
            "threat_level": str,
            "vulnerabilities": list
        },
        "duration_seconds": float
    }
}
```

## 📝 Usage Examples

### Example 1: Basic Network Scan

```python
import asyncio
from workflow_coordinator import WorkflowCoordinator

async def scan_target():
    coordinator = WorkflowCoordinator()
    await coordinator.initialize()
    
    # Execute quick scan
    result = await coordinator.execute_complete_scan(
        target="10.0.0.1",
        scan_type="quick",
        report_format="json"
    )
    
    return result

result = asyncio.run(scan_target())
```

### Example 2: Advanced Workflow with Error Handling

```python
async def advanced_scan():
    coordinator = WorkflowCoordinator()
    await coordinator.initialize()
    
    try:
        # Phase 1: Discovery
        phase1 = await coordinator.phase_1_exploration(
            target="192.168.1.0/24",
            scan_type="full"
        )
        
        if not phase1["success"]:
            print(f"Discovery failed: {phase1['error']}")
            return
        
        # Phase 2: Analysis
        phase2 = await coordinator.phase_2_analysis(
            target="192.168.1.1",
            exploration_data=phase1["data"]
        )
        
        # Check vulnerability severity
        stats = phase2["data"]["statistics"]
        if stats["critical_count"] > 0:
            print("⚠️  CRITICAL VULNERABILITIES DETECTED")
        
        # Continue with remaining phases...
        
    except Exception as e:
        print(f"Scan error: {e}")
```

### Example 3: Custom Agent Integration

```python
from agents import BaseAgent
from orchestrator import AgentRole

class CustomAgent(BaseAgent):
    async def validate_input(self, task_data):
        return "custom_param" in task_data
    
    async def execute_task(self, task_data):
        # Custom logic here
        return {"result": "custom_data"}

# Register with coordinator
custom_agent = CustomAgent("custom-001")
coordinator.orchestrator.pool.register_agent(
    Agent(name="Custom", role=AgentRole.EXECUTOR)
)
```

## 🧪 Testing

### Running Tests

```bash
# Run all tests
pytest test_suite.py -v

# Run specific test class
pytest test_suite.py::TestOrchestrator -v

# Run with logging
pytest test_suite.py -v -s
```

### Test Coverage

The test suite includes:
- Orchestrator tests (task submission, execution, status)
- Agent pool tests (registration, assignment, capacity)
- Task queue tests (priority ordering, state management)
- Dependency graph tests (tracking, execution order)
- Individual agent tests (validation, execution)
- Integration tests (full workflow)
- Data flow tests (phase data storage and retrieval)

### Example Test

```python
@pytest.mark.asyncio
async def test_complete_scan(coordinator):
    """Test complete workflow"""
    result = await coordinator.execute_complete_scan(
        "192.168.1.1",
        "quick",
        "json"
    )
    
    assert result["success"] is True
    assert len(result["workflow_results"]["phases"]) == 4
```

## 🔌 Extension Points

### Adding Custom Agents

```python
class CustomSecurityAgent(BaseAgent):
    async def validate_input(self, task_data):
        # Custom validation
        return True
    
    async def execute_task(self, task_data):
        # Custom logic
        return {"custom": "result"}

# Register with orchestrator
agent = CustomSecurityAgent("custom-id")
orchestrator.pool.register_agent(
    Agent(name="Custom", role=AgentRole.EXECUTOR)
)
```

### Custom Execution Strategies

```python
from orchestrator import OrchestrationStrategy

class RoundRobinStrategy(OrchestrationStrategy):
    async def orchestrate(self, tasks, pool):
        # Custom scheduling logic
        pass

orchestrator.set_strategy(RoundRobinStrategy())
```

### Adding Vulnerability Checks

```python
class AnalyzerAgent(BaseAgent):
    def _load_vulnerability_database(self):
        return {
            "existing": [...],
            "custom_service": [
                {
                    "cve": "CVE-XXXX-XXXXX",
                    "title": "Custom Vulnerability",
                    "severity": "high",
                    "cvss": 8.5
                }
            ]
        }
```

## 📊 System Status Monitoring

```python
# Get real-time system status
status = orchestrator.get_system_status()

print(f"Queue Size: {status['queue_size']}")
print(f"Agents: {len(status['agents'])}")
for agent in status["agents"]:
    print(f"  - {agent['name']}: {agent['utilization']:.0%} utilized")
```

## 🐛 Troubleshooting

### Task Not Executing
- Check agent capacity: `orchestrator.get_system_status()`
- Verify task dependencies are met
- Check agent logs for errors

### Phase Failure
- Review phase-specific logs
- Verify input data format
- Check agent validation logic

### Performance Issues
- Monitor queue size: `queue.get_queue_size()`
- Check agent utilization
- Consider parallel execution strategy

## 📄 File Structure

```
apex_sentinel/
├── orchestrator.py          # Core orchestration engine
├── agents.py                # Agent implementations
├── workflow_coordinator.py  # High-level workflow management
├── test_suite.py            # Comprehensive test suite
├── SYSTEM_DOCUMENTATION.py  # Detailed architecture docs
├── requirements.txt         # Python dependencies
└── README.md               # This file
```

## 📦 Dependencies

- `pydantic>=2.5.0` - Data validation
- `pytest>=7.4.3` - Testing framework
- `pytest-asyncio>=0.21.1` - Async test support

## 🤝 Contributing

To extend the system:

1. **New Agents**: Inherit from `BaseAgent`
2. **New Strategies**: Inherit from `OrchestrationStrategy`
3. **New Tools**: Add to vulnerability database
4. **Tests**: Add to `test_suite.py`

## 📞 Support

For issues or questions:
1. Check `SYSTEM_DOCUMENTATION.py` for detailed architecture
2. Review test examples in `test_suite.py`
3. Check agent-specific logs

## ⚖️ License

This system is proprietary and confidential.

## 🎯 Key Features

✅ **Multi-Agent Orchestration** - Coordinate multiple specialized agents  
✅ **Dependency Management** - Automatic task sequencing  
✅ **Priority Queuing** - Fine-grained task prioritization  
✅ **Load Balancing** - Intelligent agent assignment  
✅ **Error Handling** - Comprehensive error recovery  
✅ **Extensible Architecture** - Easy to add custom agents and strategies  
✅ **Production Ready** - No placeholder code, fully functional  
✅ **Comprehensive Testing** - 50+ test cases  
✅ **Complete Documentation** - Architecture, API, examples

---

**Version**: 1.0.0  
**Last Updated**: 2024-01-15
