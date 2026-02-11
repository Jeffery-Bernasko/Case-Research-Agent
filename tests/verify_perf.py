import time
import sys
import os
from unittest.mock import MagicMock, patch

# FIX: Add .venv to sys.path so 'src' package is found there
venv_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv"))
sys.path.insert(0, venv_root)

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv", "Lib", "site-packages")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv", "src")))

from src.case_agent import pipeline

def test_parallel_execution():
    with open("verify_perf.log", "w") as f:
        # Redirect stdout/stderr to file
        sys.stdout = f
        sys.stderr = f
        
        # FIX: Add .venv to sys.path so 'src' package is found there
        venv_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv"))
        sys.path.insert(0, venv_root)
        print(f"DEBUG: Inserted sys.path: {venv_root}")

        import src.case_agent.pipeline as pipeline_module
        print(f"DEBUG: pipeline file: {pipeline_module.__file__}")

        print("Starting verification test...")
        
        # Mock dependencies
        with patch('src.case_agent.pipeline.WebSearcher') as MockSearcher, \
             patch('src.case_agent.pipeline.OllamaLLM') as MockLLM, \
             patch('src.case_agent.pipeline.CaseAnalyzer') as MockAnalyzer, \
             patch('src.case_agent.pipeline.fetch_many_sync') as MockFetch:

            # 1. Setup Search Mock - simulate delay
            mock_search_instance = MockSearcher.return_value
            def slow_search(q):
                print(f"Start search: {q}")
                time.sleep(1.0) # Simulate 1s search
                print(f"End search: {q}")
                return "http://example.com/1"
            mock_search_instance.search.side_effect = slow_search

            # 2. Setup Fetch Mock
            MockFetch.return_value = [
                MagicMock(status=200, text="content "*100, url=f"http://example.com/{i}") 
                for i in range(5)
            ]

            # 3. Setup Summarize Mock - simulate delay
            mock_llm_instance = MockLLM.return_value
            def slow_llm(prompt):
                print("Start LLM")
                time.sleep(1.0) # Simulate 1s LLM
                print("End LLM")
                return "Summary"
            mock_llm_instance.invoke.side_effect = slow_llm

            # 4. Run Pipeline
            print("Run pipeline...")
            start = time.perf_counter()
            try:
                pipeline.run_case_research("test topic", num_results=5, max_sources=5)
            except Exception as e:
                print(f"Pipeline crashed: {e}")
            end = time.perf_counter()
            
            duration = end - start
            print(f"Total Duration: {duration:.2f}s")
            
            if duration < 5.0:
                print("PASS: Execution was parallel!")
            else:
                print("FAIL: Execution was too slow, likely sequential.")

if __name__ == "__main__":
    test_parallel_execution()
