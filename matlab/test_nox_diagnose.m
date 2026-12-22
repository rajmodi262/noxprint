function test_nox_diagnose()
% Four scenarios from the same public trip, split before grouping the alerts.
here = fileparts(mfilename('fullpath'));
x = dlmread(fullfile(here,'test_inputs.csv'),',',1,0);
expected = dlmread(fullfile(here,'test_expected.csv'),',',1,0);
assert(size(x,1)==228 && size(expected,1)==size(x,1));
worst = 0;
for j = 0:3
    selected = expected(:,1)==j;
    out = nox_diagnose(x(selected,2:end));
    delta = abs(out.probabilities - expected(selected,2:5));
    worst = max(worst,max(delta(:)));
    assert(all(delta(:) < 1e-10), 'Class outputs differ from Python.');
    assert(isequal(out.flagged, logical(expected(selected,6))), 'Decision mismatch.');
    fprintf('Scenario %d, %d / %d flagged, %s\n',j,sum(out.flagged),numel(out.flagged),out.pattern);
end
one = nox_diagnose(x(1,2:end));
assert(max(abs(one.probabilities-expected(1,2:5)))<1e-10);
fprintf('%d checks passed. Maximum absolute difference %.3g\n',size(x,1),worst);
end
