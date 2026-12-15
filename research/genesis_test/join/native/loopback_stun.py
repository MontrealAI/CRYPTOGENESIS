import socket,struct,threading
sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
sock.bind(('127.0.0.1',0))
def process():
 while True:
  data,client=sock.recvfrom(1500)
  if len(data)<20 or data[:2]!=b'\x00\x01':continue
  attr=struct.pack('!HHHHI',32,8,1,client[1]^0x2112,int.from_bytes(socket.inet_aton(client[0]))^0x2112a442)
  sock.sendto(b'\x01\x01\x00\x0c'+data[4:20]+attr,client)
threading.Thread(target=process,daemon=True).start()
