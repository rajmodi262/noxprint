function [low, middle, high] = nox_outlook(normal_ratio, now_ratio)
%NOX_OUTLOOK  Forecast NOx per CO2 for the next half hour of driving, as a multiple of the usual level.
%   normal_ratio and now_ratio are g NOx per kg CO2 in the five-minute windows of the first and second half.
%   [low, middle, high] is the 80% range with its middle. All are NaN if there are fewer than 60 windows.
%   This numerical kernel matches outlook(). Apply recent-history checks before display.
%   Example:
%     [~, r] = nox_score(nox_gs, co2_gs, exhaust_c, cold, bad); h = floor(numel(r) / 2);
%     [low, middle, high] = nox_outlook(r(1:h), r(h + 6:end))
WEIGHTS = [0.093979; -0.242097; 0.24152; -0.023627]; BAND = 0.705154; OFFSET = 0.05;
low = NaN; middle = NaN; high = NaN;
normal = log(normal_ratio(:) + OFFSET); now = log(now_ratio(:) + OFFSET);
v = [normal(max(1, end - 59):end); now];
if numel(v) < 60
    return
end
v = v(end - 59:end); x = (0:59)' - 29.5;
rows = (1:30)' + (0:30);                  % implicit expansion: every column is one window of 30
smooth = median(v(rows));
last = smooth(end); before = smooth(1); own = median(normal);
change = [median(v(end - 9:end)) - last, last - before, x' * v / (x' * x) * 30, own - last] * WEIGHTS;
usual = max(median(normal_ratio(:)), 1e-6);
range = max(0, exp(last + change + [-BAND, 0, BAND]) - OFFSET) / usual;
low = range(1); middle = range(2); high = range(3);
end
