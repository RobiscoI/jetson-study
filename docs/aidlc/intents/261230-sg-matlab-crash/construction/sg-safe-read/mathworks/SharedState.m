classdef SharedState < handle
    % One struct-valued property. A timer callback replaces it while the main code only reads it.
    properties
        S = struct("Id", 1, "T", zeros(1, 0))
    end
end
