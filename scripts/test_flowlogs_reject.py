import socket

ips = [
    "100.54.32.132",
    "13.221.151.145"
]

print("=== Generation de trafic REJECT vers le port 9999 ===")

for ip in ips:
    print(f"\nTest vers {ip}:9999")

    for attempt in range(5):
        sock = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )
        sock.settimeout(1)

        try:
            sock.connect((ip, 9999))
            print(
                f"  tentative {attempt + 1}: "
                "connexion acceptee"
            )
        except Exception:
            print(
                f"  tentative {attempt + 1}: "
                "connexion rejetee/non etablie"
            )
        finally:
            sock.close()

print("\nTests termines.")
