import socket
import threading
import time
import json
import argparse
import sys

# Configuração
BROADCAST_IP = '<broadcast>'
DEFAULT_PORT = 5000
BUFFER_SIZE = 1024
HEARTBEAT_INTERVAL = 2
TIMEOUT_LEADER = 6
DISCOVERY_INTERVAL = 5

class WirelessNode:
    def __init__(self, node_id, port):
        self.node_id = node_id
        self.port = port
        self.peers = {}  # {node_id: (ip, port)}
        self.leader_id = None
        self.running = True
        self.election_in_progress = False
        self.last_leader_heartbeat = time.time()
        
        # Configurar socket UDP
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.sock.bind(('', self.port))
        except Exception as e:
            print(f"Erro ao vincular à porta {self.port}: {e}")
            sys.exit(1)
            
        print(f"Nó {self.node_id} iniciado na porta {self.port}")

    def start(self):
        # Iniciar thread de escuta
        threading.Thread(target=self.receive_messages, daemon=True).start()
        # Iniciar thread de tarefas periódicas
        threading.Thread(target=self.periodic_tasks, daemon=True).start()
        
        # Manter thread principal viva
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nParando o nó...")
            self.running = False

    def send_message(self, message, address):
        try:
            data = json.dumps(message).encode('utf-8')
            self.sock.sendto(data, address)
        except Exception as e:
            pass

    def smart_broadcast(self, message):
        # Envia para o endereço de broadcast na porta atual e na porta padrão
        try:
            self.send_message(message, ('<broadcast>', self.port))
            if self.port != DEFAULT_PORT:
                self.send_message(message, ('<broadcast>', DEFAULT_PORT))
        except Exception:
            pass

    def receive_messages(self):
        while self.running:
            try:
                data, addr = self.sock.recvfrom(BUFFER_SIZE)
                message = json.loads(data.decode('utf-8'))
                self.handle_message(message, addr)
            except Exception as e:
                print(f"Erro ao receber: {e}")

    def handle_message(self, message, addr):
        msg_type = message.get('type')
        sender_id = message.get('sender_id')
        
        # Ignorar próprias mensagens
        if sender_id == self.node_id:
            return

        # Descoberta
        if msg_type == 'HELLO':
            if sender_id not in self.peers:
                print(f"Novo par descoberto: Nó {sender_id} em {addr}")
            self.peers[sender_id] = addr

        elif msg_type == 'ELECTION':
            print(f"Recebido ELEIÇÃO do Nó {sender_id}")
            if sender_id < self.node_id:
                # Eu sou maior, eu assumo
                self.send_message({'type': 'OK', 'sender_id': self.node_id}, addr)
                self.start_election()
            else:
                pass

        elif msg_type == 'OK':
            print(f"Recebido OK do Nó {sender_id}. Eu não sou o líder.")
            self.election_in_progress = False

        elif msg_type == 'COORDINATOR':
            print(f"Nó {sender_id} é o novo LÍDER")
            self.leader_id = sender_id
            self.election_in_progress = False
            self.last_leader_heartbeat = time.time()
            self.peers[sender_id] = addr

        elif msg_type == 'HEARTBEAT':
            if sender_id == self.leader_id:
                self.last_leader_heartbeat = time.time()
            elif self.leader_id is not None and sender_id > self.leader_id:
                pass

    def start_election(self):
        if self.election_in_progress:
            return
            
        print(f"Nó {self.node_id} iniciando ELEIÇÃO")
        self.election_in_progress = True
        self.leader_id = None
        
        # Encontrar pares com ID maior
        higher_nodes = [pid for pid in self.peers if pid > self.node_id]
        
        if not higher_nodes:
            self.declare_victory()
        else:
            for pid in higher_nodes:
                self.send_message({'type': 'ELECTION', 'sender_id': self.node_id}, self.peers[pid])
            
            self.election_start_time = time.time()

    def declare_victory(self):
        print(f"Eu (Nó {self.node_id}) sou o LÍDER!")
        self.leader_id = self.node_id
        self.election_in_progress = False
        msg = {'type': 'COORDINATOR', 'sender_id': self.node_id}
        self.smart_broadcast(msg)

    def periodic_tasks(self):
        while self.running:
            current_time = time.time()
            
            # 1. Broadcast de Descoberta
            if int(current_time) % DISCOVERY_INTERVAL == 0:
                self.smart_broadcast({'type': 'HELLO', 'sender_id': self.node_id})
            
            # 2. Lógica do Líder: Enviar Heartbeat
            if self.leader_id == self.node_id:
                self.smart_broadcast({'type': 'HEARTBEAT', 'sender_id': self.node_id})
            
            # 3. Lógica do Seguidor: Verificar Timeout do Líder
            else:
                if self.leader_id and (current_time - self.last_leader_heartbeat > TIMEOUT_LEADER):
                    print("Timeout do líder detectado! Iniciando eleição.")
                    self.start_election()
                elif self.leader_id is None and not self.election_in_progress:
                    # Nenhum líder conhecido, iniciar eleição se houver pares
                    if len(self.peers) > 0:
                         self.start_election()

            # 4. Timeout da Eleição (se esperando por OK)
            if self.election_in_progress and self.leader_id is None:
                higher_nodes = [pid for pid in self.peers if pid > self.node_id]
                if not higher_nodes:
                     self.declare_victory()
                else:
                    if current_time - self.election_start_time > 2.0: 
                        print("Timeout da eleição (nenhum OK recebido). Declarando vitória.")
                        self.declare_victory()

            time.sleep(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Nó de Eleição Sem Fio')
    parser.add_argument('--id', type=int, required=True, help='ID Único do Nó')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT, help='Porta para vincular (padrão: 5000)')
    args = parser.parse_args()

    node = WirelessNode(args.id, args.port)
    node.start()
