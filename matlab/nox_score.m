function [score, ratio, efficiency, reference, start] = nox_score(nox_gs, co2_gs, exhaust_c, cold, bad)
%NOX_SCORE  Compare the second half of a trip with the engine's own first half.
%   Inputs are 1 Hz column vectors: NOx and CO2 in g/s, exhaust temperature in C,
%   cold = 1 while the catalyst is warming up, bad = 1 during zero checks or filter cleaning.
%   score       lasting rise of log NOx per kg CO2 (0.69 is about twice the engine's normal)
%   ratio       g NOx per kg CO2 in each usable five-minute window
%   efficiency  Cold-Start Key estimate of catalyst efficiency in percent (NaN without cold driving)
%   start       first row of the half hour behind each score, so start / 3600 is the time in hours
%   Example: run nox_score_demo. Tests: run test_nox_score.
%   A NaN in cold counts as warm, as in the Python app. A gap in time must be filled with NaN rows first.
%   No toolboxes are needed. It gives the same numbers as src/noxprint/method.py and coldkey.py.

if nargin ~= 5
    error('nox_score:inputs', 'Give five inputs: nox_gs, co2_gs, exhaust_c, cold, bad.');
end
lengths = [numel(nox_gs), numel(co2_gs), numel(exhaust_c), numel(cold), numel(bad)];
if any(lengths ~= lengths(1))
    error('nox_score:size', 'All five inputs need the same length.');
end
names = {'nox_gs', 'co2_gs', 'exhaust_c', 'cold', 'bad'}; values = {nox_gs, co2_gs, exhaust_c, cold, bad};
for k = 1:5
    if ~(isnumeric(values{k}) || islogical(values{k})) || ~isreal(values{k}) || (~isvector(values{k}) && ~isempty(values{k}))
        error('nox_score:type', '%s must be one row or column of real numbers.', names{k});
    end
end
nox_gs = double(nox_gs); co2_gs = double(co2_gs); exhaust_c = double(exhaust_c);   % whole-number types would round 0.02 g/s to 0
nox_gs(isinf(nox_gs)) = NaN; co2_gs(isinf(co2_gs)) = NaN;
if median(nox_gs(~isnan(nox_gs))) > 5
    warning('nox_score:unit', 'NOx is above 5 g/s most of the time. Is it in ppm? nox_score_demo shows the conversion.');
end
if any(~isnan(nox_gs)) && all(nox_gs(~isnan(nox_gs)) == 0)
    warning('nox_score:dead', 'NOx is 0 in the whole trip. A score of 0 then means a dead sensor, not a good engine.');
end
nox_gs = nox_gs(:); co2_gs = co2_gs(:); exhaust_c = exhaust_c(:); cold = cold(:); bad = bad(:);

WINDOW = 300; STEP = 60; MIN_USABLE = 200; OFFSET = 0.05; PERSIST = 30;

ok = ~isnan(nox_gs) & ~isnan(co2_gs) & ~isnan(exhaust_c) & cold ~= 1 & bad ~= 1;
first = (1:STEP:numel(nox_gs) - WINDOW + 1)';
usable = window_sum(double(ok), ok, first, WINDOW);
nox = window_sum(nox_gs, ok, first, WINDOW);
co2 = window_sum(co2_gs, ok, first, WINDOW) / 1000;
keep = usable >= MIN_USABLE & co2 > 0.1;
ratio = max(nox(keep) ./ co2(keep), 0);

begins = first(keep);
half = floor(numel(ratio) / 2);
normal = median(log(ratio(1:half) + OFFSET));
rise = log(ratio(half + 6:end) + OFFSET) - normal;   % five windows are skipped because neighbours overlap
n = numel(rise) - PERSIST + 1;
score = zeros(max(n, 0), 1);
for k = 1:n
    score(k) = median(rise(k:k + PERSIST - 1));
end
start = begins(half + 5 + (1:numel(score)));
start = start(:);
if isempty(score)
    warning('nox_score:short', 'Not enough data: %d usable windows, so no score is given.', numel(ratio));
end

reference = ratio_between(100, 175);
if reference >= 1 && reference <= 15
    efficiency = 100 * (1 - ratio_between(250, 400) / reference);
else
    reference = NaN; efficiency = NaN;
end

    function r = ratio_between(low, high)
        in = exhaust_c >= low & exhaust_c < high & bad ~= 1 & co2_gs > 1 & ~isnan(nox_gs);
        r = NaN;
        if sum(in) >= 120
            r = sum(nox_gs(in)) / sum(co2_gs(in)) * 1000;
        end
    end
end

function s = window_sum(x, ok, first, width)
% Running totals: every window costs one subtraction, whatever its width.
x(~ok) = 0;
t = [0; cumsum(x)];
s = t(first + width) - t(first);
end
