function notes = addNote(notes, text, when, maxLines)
% sgapp.addNote  알림 목록 끝에 "HH:mm:ss 내용" 한 줄을 더하고 maxLines줄(기본 20)만 남긴다.
%   notes = sgapp.addNote(notes, text)                 지금 시각
%   notes = sgapp.addNote(notes, text, when, maxLines)
%   오래된 줄부터 버린다. 여러 줄인 글은 한 줄로 이어 붙인다.
arguments
    notes (:,1) string
    text (1,1) string
    when (1,1) datetime = datetime("now")
    maxLines (1,1) double {mustBeInteger, mustBePositive} = 20
end
when.Format = "HH:mm:ss";
line = string(when) + " " + strjoin(strip(splitlines(text)), " ");
notes = [notes; line];
if numel(notes) > maxLines
    notes = notes(end - maxLines + 1:end);
end
end
