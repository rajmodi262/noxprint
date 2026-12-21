%TEST_NOX_SCORE  Checks with known answers. Press Run; it stops at the first wrong answer.
addpath(fileparts(mfilename('fullpath')));
n = 4 * 3600; co2 = 10 * ones(n, 1); warm = 300 * ones(n, 1); no = zeros(n, 1);
nox = 0.02 * ones(n, 1);                                        % 0.02 g NOx in 10 g CO2 is 2 g/kg

[s, r] = nox_score(nox, co2, warm, no, no);
assert(all(abs(r - 2) < 1e-9) && all(abs(s) < 1e-9));           % a steady truck scores zero
assert(numel(r) == floor((n - 300) / 60) + 1);                  % one window a minute

high = nox; high(n / 2 + 1:end) = 0.0405;                       % (4.05 + 0.05) / (2 + 0.05) is exactly 2
s = nox_score(high, co2, warm, no, no);
assert(abs(s(end) - log(2)) < 1e-9);                            % twice the usual level scores 0.69

spike = nox; spike(3 * 3600:3 * 3600 + 120) = 1;                % two bad minutes must not raise the score
assert(max(nox_score(spike, co2, warm, no, no)) < 1e-9);

gap = nox; gap(1:30:end) = NaN;                                 % missing readings are left out, not counted as zero
[~, r] = nox_score(gap, co2, warm, no, no);
assert(all(abs(r - 2) < 1e-9));

[~, r] = nox_score(nox, co2, warm, no, ones(n, 1));
assert(isempty(r));                                             % nothing is judged during filter cleaning
[s, r] = nox_score(nox(1:100), co2(1:100), warm(1:100), no(1:100), no(1:100));
assert(isempty(s) && isempty(r));                               % too short gives no score, not an error

temp = warm; temp(1:600) = 150; mixed = nox; mixed(1:600) = 0.2; % cold: 20 g/kg is outside the believable range
[~, ~, e, ref] = nox_score(mixed, co2, temp, no, no);
assert(isnan(e) && isnan(ref));
mixed(1:600) = 0.04;                                            % cold 4 g/kg, warm 2 g/kg: half is removed
[~, ~, e, ref] = nox_score(mixed, co2, temp, no, no);
assert(abs(ref - 4) < 1e-9 && abs(e - 50) < 1e-9);

[a, b] = nox_score(nox', co2', warm', no', no'); [c, d] = nox_score(nox, co2, warm, no, no);
assert(isequal(a, c) && isequal(b, d));                         % rows or columns, same answer
failed = false;
try
    nox_score(nox(1:end-1), co2, warm, no, no);
catch e
    failed = strcmp(e.identifier, 'nox_score:size');
end
assert(failed);                                                 % different lengths are refused

[a, b] = nox_score(int32(100 * nox), int32(100 * co2), warm, false(n, 1), false(n, 1));
assert(all(abs(b - 2) < 1e-9) && all(abs(a) < 1e-9));           % whole-number and logical inputs give the same answer
broken = nox; broken(5) = Inf; [~, r] = nox_score(broken, co2, warm, no, no);
assert(all(isfinite(r)));                                       % one infinite reading is left out
for wrong = {'text', {1}, ones(100, 2)}
    failed = false;
    try
        w = wrong{1}; nox_score(w, w, w, w, w);
    catch e
        failed = strcmp(e.identifier, 'nox_score:type');
    end
    assert(failed);                                             % text, cells and tables are refused by name
end
said = evalc('nox_score(0 * nox, co2, warm, no, no);');
assert(~isempty(strfind(said, 'NOx is 0 in the whole trip')));  % a dead sensor is named, not scored as good
said = evalc('nox_score(50 * ones(n, 1), co2, warm, no, no);');
assert(~isempty(strfind(said, 'Is it in ppm?')));               % ppm given as g/s is noticed
said = evalc('s = nox_score(nox(1:100), co2(1:100), warm(1:100), no(1:100), no(1:100));');
assert(isempty(s) && ~isempty(strfind(said, 'Not enough data')));
unknown = no; unknown(1:10:end) = NaN; [~, r] = nox_score(nox, co2, warm, unknown, no);
assert(all(abs(r - 2) < 1e-9));                                 % an unknown cold flag counts as warm
step = nox; step(3 * 3600 + 1:end) = 0.06; [s, ~, ~, ~, start] = nox_score(step, co2, warm, no, no);
alarm = start(find(s > 0.5, 1));                                % half of the 30 windows must be high first
assert(numel(start) == numel(s) && abs(alarm + 15 * 60 - 3 * 3600) < 300);
disp('All nox_score tests passed');
