classdef UdpReceiver < handle
    % UdpReceiver  시험용 UDP 받는 쪽(MATLAB의 .NET 인터페이스, System.Net.Sockets.Socket).
    %
    %   r = UdpReceiver()          127.0.0.1의 임시 포트에 묶는다(r.Port)
    %   r = UdpReceiver(port)      정한 포트에 묶는다
    %   n = r.poll()               지금 도착한 데이터그램을 모두 읽어 쌓고 새로 받은 수를 돌려준다(막히지 않음)
    %   d = r.Datagrams            쌓인 것(struct 배열, 읽을 때 만든다)
    %   r.clear()                  쌓인 것을 비운다
    %   r.close()
    %
    % r.Datagrams의 필드: from("주소:포트"), length(바이트), type, seq, payloadLen, firstSample, numCh,
    % nSamples(DATA가 아니면 NaN), headerOk(magic "SDRP", version 1, reserved 0이고 DATA면 fmt 1),
    % iq(KeepData가 true일 때만 int16 n x 2C, 아니면 빈 값).
    % 수신 버퍼는 16 MiB로 둔다. 시험이 poll()을 늦게 불러도 PC 안에서는 잃지 않게 하려는 것이다. 받은 값은 열마다
    % 숫자 배열에 쌓아(두 배씩 늘림) 데이터그램이 많아도 poll()이 느려지지 않게 한다.

    properties
        KeepData (1,1) logical = false
    end

    properties (SetAccess = private)
        Port (1,1) double = NaN
        Count (1,1) double = 0          % 쌓인 수
    end

    properties (Dependent)
        Datagrams
    end

    properties (Access = private)
        Socket = []
        Buffer
        Columns                         % Count x 9: length, type, seq, payloadLen, firstSample, numCh, nSamples, from 번호,
                                        % headerOk
        FromList (1,:) string = strings(1, 0)
        Iq = {}
    end

    methods
        function obj = UdpReceiver(port)
            if nargin < 1
                port = 0;
            end
            NET.addAssembly("System");
            s = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                System.Net.Sockets.SocketType.Dgram, System.Net.Sockets.ProtocolType.Udp);
            try
                s.ReceiveBufferSize = int32(16 * 1024 * 1024);
                s.Bind(System.Net.IPEndPoint(System.Net.IPAddress.Parse('127.0.0.1'), port));
                s.Blocking = false;
            catch err
                s.Close();
                rethrow(err);
            end
            obj.Socket = s;
            obj.Port = double(s.LocalEndPoint.Port);
            obj.Buffer = NET.createArray("System.Byte", 2048);   % 데이터그램은 1,472바이트 이하
            obj.clear();
        end

        function delete(obj)
            obj.close();
        end

        function close(obj)
            if ~isempty(obj.Socket)
                try
                    obj.Socket.Close();
                catch
                end
                obj.Socket = [];
            end
        end

        function clear(obj)
            obj.Columns = NaN(1024, 9);
            obj.Count = 0;
            obj.Iq = cell(1024, 1);
        end

        function n = poll(obj)
            n = 0;
            if isempty(obj.Socket)
                return
            end
            sock = obj.Socket;
            buffer = obj.Buffer;
            flags = System.Net.Sockets.SocketFlags.None;
            from = System.Net.IPEndPoint(System.Net.IPAddress.Any, 0);
            keep = obj.KeepData;
            while sock.Available > 0
                try
                    [got, from] = sock.ReceiveFrom(buffer, 0, 2048, flags, from);
                catch
                    break   % 10035(읽을 것 없음) 등
                end
                b = uint8(buffer);
                b = reshape(b(1:double(got)), 1, []);
                row = UdpReceiver.parse(b);
                fromText = string(from.ToString());
                index = find(obj.FromList == fromText, 1);
                if isempty(index)
                    obj.FromList(end + 1) = fromText;
                    index = numel(obj.FromList);
                end
                row(8) = index;
                k = obj.Count + 1;
                if k > size(obj.Columns, 1)
                    obj.Columns = [obj.Columns; NaN(size(obj.Columns))];
                    obj.Iq = [obj.Iq; cell(size(obj.Iq))];
                end
                obj.Columns(k, :) = row;
                if keep && row(2) == double(sdrp.Type.Data) && numel(b) > 32
                    obj.Iq{k} = reshape(typecast(b(33:end), "int16"), 2 * row(6), []).';
                end
                obj.Count = k;
                n = n + 1;
            end
        end

        function d = get.Datagrams(obj)
            c = obj.Columns(1:obj.Count, :);
            if obj.Count == 0
                d = struct("from", {}, "length", {}, "type", {}, "seq", {}, "payloadLen", {}, ...
                    "firstSample", {}, "numCh", {}, "nSamples", {}, "headerOk", {}, "iq", {});
                return
            end
            iq = obj.Iq(1:obj.Count);
            empty = cellfun(@isempty, iq);
            iq(empty) = {int16([])};
            from = obj.FromList(c(:, 8));   % FromList가 하나뿐이면 색인의 모양(열)을 따르므로 아래에서 열로 맞춘다
            d = struct("from", num2cell(from(:)), "length", num2cell(c(:, 1)), ...
                "type", num2cell(c(:, 2)), "seq", num2cell(c(:, 3)), "payloadLen", num2cell(c(:, 4)), ...
                "firstSample", num2cell(c(:, 5)), "numCh", num2cell(c(:, 6)), "nSamples", num2cell(c(:, 7)), ...
                "headerOk", num2cell(c(:, 9) == 1), "iq", iq).';
        end
    end

    methods (Static, Access = private)
        function row = parse(b)
            % [length, type, seq, payloadLen, firstSample, numCh, nSamples, (from 자리), headerOk]
            % headerOk: ICD v1.0 헤더의 magic("SDRP"), version(1), reserved(0)와, DATA면 fmt(1)가 맞음(1) / 아님(0).
            row = [numel(b), NaN(1, 7), 0];
            if numel(b) >= 16
                row(2) = double(b(6));
                row(3) = double(typecast(b(9:12), "uint32"));
                row(4) = double(typecast(b(13:16), "uint32"));
                row(9) = isequal(b(1:5), uint8([83 68 82 80 1])) && all(b(7:8) == 0);
            end
            if row(2) == double(sdrp.Type.Data)
                if numel(b) >= 32
                    row(5) = double(typecast(b(17:24), "uint64"));
                    row(6) = double(typecast(b(25:26), "uint16"));
                    row(7) = double(typecast(b(29:32), "uint32"));
                    row(9) = row(9) && typecast(b(27:28), "uint16") == 1;
                else
                    row(9) = 0;
                end
            end
        end
    end
end
