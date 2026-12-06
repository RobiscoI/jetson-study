classdef tSdrpPacket < matlab.unittest.TestCase
    % +sdrp 패키지의 패킷 만들기·읽기 시험.
    % Python 쪽과 같은 시험 벡터(sw/shared/sdrp/vectors/packet_vectors.json)를 읽는다.

    properties
        Vec
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            file = fullfile(here, '..', '..', '..', 'shared', 'sdrp', 'vectors', 'packet_vectors.json');
            tc.Vec = jsondecode(fileread(file, Encoding = "UTF-8"));
        end
    end

    methods (Test)
        function hostIsLittleEndian(tc)
            % typecast는 PC의 바이트 순서를 그대로 쓴다. ICD는 리틀 엔디언이다.
            [~, ~, endian] = computer;
            tc.verifyEqual(endian, 'L');
        end

        function magicValue(tc)
            tc.verifyEqual(double(sdrp.Type.Magic), tc.Vec.magic);
            tc.verifyEqual(char(typecast(sdrp.Type.Magic, 'uint8')), 'SDRP');
        end

        function headers(tc)
            tc.assertNotEmpty(tc.Vec.headers);
            for v = tc.Vec.headers.'
                want = tSdrpPacket.unhex(v.hex);
                tc.verifyEqual(sdrp.packHeader(v.type, v.seq, v.payload_len), want);
                got = sdrp.unpackHeader(want);
                tc.verifyEqual([got.type, got.seq, got.payloadLen], [v.type, v.seq, v.payload_len]);
            end
        end

        function seqWraps(tc)
            header = sdrp.unpackHeader(sdrp.packHeader(sdrp.Type.Ack, 2^32, 8));
            tc.verifyEqual(header.seq, 0);
            header = sdrp.unpackHeader(sdrp.packHeader(sdrp.Type.Ack, 2^32 + 5, 8));
            tc.verifyEqual(header.seq, 5);
        end

        function badHeaders(tc)
            for v = tc.Vec.bad_headers.'
                bytes = tSdrpPacket.unhex(v.hex);
                if v.why == "magic"
                    tc.verifyError(@() sdrp.unpackHeader(bytes), 'sdrp:badMagic');
                else
                    tc.verifyError(@() sdrp.unpackHeader(bytes), 'sdrp:badVersion');
                end
            end
            tc.verifyError(@() sdrp.unpackHeader(zeros(1, 15, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackHeader(zeros(1, 17, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackHeader(zeros(1, 16)), 'sdrp:badLength');
        end

        function configs(tc)
            tc.assertNotEmpty(tc.Vec.configs);
            for v = tc.Vec.configs.'
                cfg = sdrp.unpackConfig(tSdrpPacket.unhex(v.hex));
                tc.verifyEqual([cfg.fcHz, cfg.fsHz, cfg.bwHz, cfg.chMask, cfg.gainMode, cfg.gainDb, cfg.pktSamples], ...
                    [v.fc_hz, v.fs_hz, v.bw_hz, v.ch_mask, v.gain_mode, v.gain_db, v.pkt_samples]);
            end
            tc.verifyError(@() sdrp.unpackConfig(zeros(1, 23, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackConfig(zeros(1, 25, 'uint8')), 'sdrp:badLength');
        end

        function starts(tc)
            for v = tc.Vec.starts.'
                tc.verifyEqual(sdrp.unpackStart(tSdrpPacket.unhex(v.hex)), v.n_blocks);
            end
            tc.verifyEqual(sdrp.unpackStart(uint8([255 255 255 255])), 2^32 - 1);
            tc.verifyError(@() sdrp.unpackStart(zeros(1, 3, 'uint8')), 'sdrp:badLength');
        end

        function acks(tc)
            tc.assertNotEmpty(tc.Vec.acks);
            for v = tc.Vec.acks.'
                tc.verifyEqual(sdrp.packAck(v.cmd_type, v.status), tSdrpPacket.unhex(v.hex));
            end
            tc.verifyEqual(double([sdrp.Status.Ok, sdrp.Status.Eio, sdrp.Status.Einval, sdrp.Status.Enosys]), ...
                [0 -5 -22 -38]);
        end

        function transportConstants(tc)
            % 팀 ICD 확장 제안(실험 기능)의 값. docs/proposals/sdr-icd-udp-draft.md 6절, 8.2절
            tc.verifyEqual(double([sdrp.Type.Transport, sdrp.Type.TransportTcp, sdrp.Type.TransportUdp]), [19 0 1]);
            tc.verifyEqual([sdrp.Type.TransportSize, sdrp.Type.UdpMaxDatagram], [8 1472]);
        end

        function transports(tc)
            % 맞는 것과 틀린 것을 모두 읽고, 값 검사의 결과가 벡터의 status와 같다.
            tc.assertNotEmpty(tc.Vec.transports);
            seen = [];
            for v = tc.Vec.transports.'
                bytes = tSdrpPacket.unhex(v.hex);
                t = sdrp.unpackTransport(bytes);
                tc.verifyEqual([t.dataTransport, t.reserved0, t.udpPort, t.reserved1], ...
                    [v.data_transport, v.reserved0, v.udp_port, v.reserved1], v.why);
                [status, reason] = sdrp.checkTransport(t);
                tc.verifyClass(status, 'int32', v.why);
                tc.verifyEqual(double(status), v.status, v.why);
                seen(end+1) = v.status; %#ok<AGROW>
                if v.status == 0
                    tc.verifyEqual(reason, "", v.why);
                    tc.verifyEqual(sdrp.packTransport(v.data_transport, v.udp_port), bytes, v.why);
                else
                    tc.verifyGreaterThan(strlength(reason), 0, v.why);
                end
            end
            tc.verifyEqual(unique(seen), [-22 0]);
        end

        function transportMessages(tc)
            % 헤더와 Payload를 이은 메시지가 제안 6절의 예와 같다(FR-24).
            tc.assertNotEmpty(tc.Vec.transport_messages);
            for v = tc.Vec.transport_messages.'
                got = [sdrp.packHeader(sdrp.Type.Transport, v.seq, sdrp.Type.TransportSize), ...
                    sdrp.packTransport(v.data_transport, v.udp_port)];
                tc.verifyEqual(got, tSdrpPacket.unhex(v.hex), v.why);
            end
            % 제안 6절의 예를 벡터 파일을 거치지 않고 한 번 더 적어 확인한다.
            want = uint8([83 68 82 80, 1, 19, 0 0, 0 0 0 0, 8 0 0 0, 1, 0, 80 195, 0 0 0 0]);
            tc.verifyEqual([sdrp.packHeader(sdrp.Type.Transport, 0, 8), ...
                sdrp.packTransport(sdrp.Type.TransportUdp, 50000)], want);
        end

        function transportErrors(tc)
            tc.verifyError(@() sdrp.unpackTransport(zeros(1, 0, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackTransport(zeros(1, 7, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackTransport(zeros(1, 9, 'uint8')), 'sdrp:badLength');
            tc.verifyError(@() sdrp.unpackTransport(zeros(1, 8)), 'sdrp:badLength');
            tc.verifyError(@() sdrp.packTransport(256, 0), 'MATLAB:validators:mustBeInRange');
            tc.verifyError(@() sdrp.packTransport(-1, 0), 'MATLAB:validators:mustBeInRange');
            tc.verifyError(@() sdrp.packTransport(1, 65536), 'MATLAB:validators:mustBeInRange');
            tc.verifyError(@() sdrp.packTransport(1, -1), 'MATLAB:validators:mustBeInRange');
            tc.verifyError(@() sdrp.packTransport(0.5, 0), 'MATLAB:validators:mustBeInteger');
        end

        function udpLimits(tc)
            % DATA 메시지 = 32 + pkt_samples * 채널 수 * 4바이트가 1,472바이트를 넘지 않는 상한(제안 8.2)
            tc.verifyEqual([sdrp.udpMaxPktSamples(1), sdrp.udpMaxPktSamples(2)], [360 180]);
            for numCh = [1 2]
                top = sdrp.udpMaxPktSamples(numCh);
                iq = zeros(top, 2 * numCh, 'int16');
                tc.verifyNumElements(sdrp.packDataStream(0, 0, numCh, top, iq), sdrp.Type.UdpMaxDatagram);
                over = zeros(top + 1, 2 * numCh, 'int16');
                tc.verifyGreaterThan(numel(sdrp.packDataStream(0, 0, numCh, top + 1, over)), sdrp.Type.UdpMaxDatagram);
            end
            tc.verifyError(@() sdrp.udpMaxPktSamples(3), 'MATLAB:validators:mustBeMember');
            tc.verifyError(@() sdrp.udpMaxPktSamples(0), 'MATLAB:validators:mustBeMember');
        end

        function data(tc)
            tc.assertNotEmpty(tc.Vec.data);
            for v = tc.Vec.data.'
                iq = reshape(int16(v.iq), 2 * v.num_ch, []).';
                tc.verifySize(iq, [v.n_samples, 2 * v.num_ch]);
                tc.verifyEqual(sdrp.packData(v.first_sample, v.num_ch, iq), tSdrpPacket.unhex(v.hex));
            end
            tc.verifyError(@() sdrp.packData(0, 2, zeros(4, 2, 'int16')), 'sdrp:badShape');
        end

        function dataStreamMatchesSingleMessages(tc)
            % 한꺼번에 만든 결과가 메시지마다 만든 결과와 같다. seq가 돌아가는 경계와
            % first_sample이 2^32를 넘는 위치를 포함한다.
            for numCh = [1 2]
                pkt = 7;
                blocks = 5;
                firstSeq = 2^32 - 2;
                firstSample = 2^32 - 10;
                iq = int16(randi([-32768 32767], blocks * pkt, 2 * numCh));
                want = uint8([]);
                for k = 0:blocks-1
                    payload = sdrp.packData(firstSample + k * pkt, numCh, iq(k*pkt+1:(k+1)*pkt, :));
                    want = [want, sdrp.packHeader(sdrp.Type.Data, firstSeq + k, numel(payload)), payload]; %#ok<AGROW>
                end
                tc.verifyEqual(sdrp.packDataStream(firstSeq, firstSample, numCh, pkt, iq), want);
            end
            tc.verifyError(@() sdrp.packDataStream(0, 0, 1, 4, zeros(6, 2, 'int16')), 'sdrp:badShape');
        end

        function configRanges(tc)
            good = struct('fcHz', 915e6, 'fsHz', 1e6, 'bwHz', 1e6, 'chMask', 1, ...
                'gainMode', 0, 'gainDb', 0, 'pktSamples', 4096);
            tc.verifyEqual(sdrp.checkConfig(good), sdrp.Status.Ok);
            % {필드, 통과해야 하는 값, 거절해야 하는 값}
            cases = {
                'fcHz',       [70e6, 6e9],                    [70e6 - 1, 6e9 + 1, 0]
                'fsHz',       [250000, 500000, 1e6, 2e6],     [0, 1, 300000, 249999, 2000001, 5e6, 61.44e6]
                'bwHz',       [1, 56e6],                      [0, 56e6 + 1]
                'chMask',     [1, 2, 3],                      [0, 4, 255]
                'gainMode',   [0, 1, 2],                      [3, 255]
                'gainDb',     [-32768, 0, 32767],             []
                'pktSamples', [1, 262144],                    [0, 262145, 2^32 - 1]
                };
            for row = 1:size(cases, 1)
                for value = cases{row, 2}
                    cfg = good;
                    cfg.(cases{row, 1}) = value;
                    [status, reason] = sdrp.checkConfig(cfg);
                    tc.verifyEqual(status, sdrp.Status.Ok, sprintf('%s = %g', cases{row, 1}, value));
                    tc.verifyEqual(reason, "");
                end
                for value = cases{row, 3}
                    cfg = good;
                    cfg.(cases{row, 1}) = value;
                    [status, reason] = sdrp.checkConfig(cfg);
                    tc.verifyEqual(status, sdrp.Status.Einval, sprintf('%s = %g', cases{row, 1}, value));
                    tc.verifyGreaterThan(strlength(reason), 0);
                end
            end
        end
    end

    methods (Static)
        function bytes = unhex(text)
            bytes = uint8(sscanf(text, '%2x')).';
        end
    end
end
