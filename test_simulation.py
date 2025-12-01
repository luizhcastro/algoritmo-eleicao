import subprocess
import time
import sys
import os

def run_simulation():
    print("Iniciando simulação com 3 nós...")
    
    # Iniciar 3 nós
    processes = []
    base_port = 5001
    
    try:
        for i in range(1, 4):
            cmd = [sys.executable, "-u", "wireless_election.py", "--id", str(i), "--port", str(base_port + i)]
            print(f"Iniciando Nó {i} na porta {base_port + i}")
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=os.getcwd())
            processes.append(p)
            
        print("\nAguardando descoberta e eleição (15 segundos)...")
        time.sleep(15)
        
        print("\n--- Verificando Saídas dos Nós ---")
        for i, p in enumerate(processes):
            # Leitura não bloqueante da saída atual
            p.terminate()
            stdout, stderr = p.communicate()
            print(f"\n[Saída do Nó {i+1}]:")
            print(stdout)
            if stderr:
                print(f"[Erro do Nó {i+1}]:")
                print(stderr)
                
    except Exception as e:
        print(f"Erro: {e}")
    finally:
        for p in processes:
            if p.poll() is None:
                p.kill()

if __name__ == "__main__":
    run_simulation()
