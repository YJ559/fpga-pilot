import socket

HOST = "127.0.0.1"
PORT = 10098

def send_cmd(cmd: str) -> str:
    with socket.create_connection((HOST, PORT), timeout=5) as s:
        s.sendall((cmd + "\n").encode("utf-8"))
        data = s.recv(65536)
        return data.decode("utf-8", errors="replace").strip()

for cmd in ["ping",
            "version", 
            "state",
            "list_sources",
            "list_constraints",
            "list_runs",
]:
    print(f">>> {cmd}")
    print(send_cmd(cmd))
    print()