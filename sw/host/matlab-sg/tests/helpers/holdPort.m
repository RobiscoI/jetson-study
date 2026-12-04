function sock = holdPort(address, port)
% holdPort  시험용: address:port에 접속을 받는 .NET 소켓을 열어 그 포트를 차지한다. 열 수 없으면 오류.
%   sock = holdPort("127.0.0.1", 5100);  ...;  sock.Close();
% 포트가 비었는지 볼 때(열었다가 바로 닫음)와 사용 중인 포트를 만들 때 쓴다. 가상 보드와 같은 방법(.NET)이라
% Instrument Control Toolbox(tcpserver)가 없어도 된다. 기본 설정의 바인드는 같은 주소·포트를 다른 소켓이
% 쓰고 있으면 실패한다(sg-app 측정 pc-run-app08의 D).
arguments
    address (1,1) string
    port (1,1) double {mustBeInteger, mustBeInRange(port, 1, 65535)}
end
NET.addAssembly("System");
sock = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
    System.Net.Sockets.SocketType.Stream, System.Net.Sockets.ProtocolType.Tcp);
try
    sock.Bind(System.Net.IPEndPoint(System.Net.IPAddress.Parse(char(address)), port));
    sock.Listen(1);
catch err
    sock.Close();
    rethrow(err);
end
end
