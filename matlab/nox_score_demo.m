%NOX_SCORE_DEMO  Read samples/example.csv, score the trip and draw it. Press Run.
here = fileparts(mfilename('fullpath')); addpath(here);
t = dlmread(fullfile(here, '..', 'samples', 'example.csv'), ',', 1, 1);     % NOx ppm, CO2 %, CO2 g/s, exhaust C; the time column is skipped
nox_ppm = t(:, 1); co2_pct = t(:, 2); co2_gs = t(:, 3); exhaust_c = t(:, 4);
nox_gs = co2_gs .* nox_ppm ./ (max(co2_pct, 0.2) * 1e4) * 46 / 44;  % same conversion as the Python app
cold = double(exhaust_c < 250);
[score, ratio, efficiency, reference] = nox_score(nox_gs, co2_gs, exhaust_c, cold, zeros(size(cold)));
fprintf('%d usable windows, largest score %.2f, efficiency %.0f%% (reference %.1f g/kg)\n', numel(ratio), max(score), efficiency, reference);
if ~exist('NO_PLOT', 'var')
    half = floor(numel(ratio) / 2);
    plot(1:half, ratio(1:half), 'k.-', half + 1:numel(ratio), ratio(half + 1:end), 'b.-');
    xlabel('Usable five-minute window'); ylabel('NOx (g/kg CO2)'); legend('First half', 'Second half'); grid on
end
