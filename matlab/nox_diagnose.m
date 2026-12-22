function out = nox_diagnose(input)
%NOX_DIAGNOSE Apply the frozen NOxPrint classifier to eligible check features.
% Input is a Workbench "MATLAB inputs" CSV path or an N-by-20 matrix in
% the model header order (omit end_h for numeric input). Each call is one trip.
% Column order of out.probabilities: unchanged, loss, drift, stuck.
% These are classifier outputs and do not measure field fault probabilities.

here = fileparts(mfilename('fullpath'));
file = fullfile(here,'classifier.csv');
header = read_header(file);
model = dlmread(file,',',1,0);
params = model(1,:);
nodes = model(2:end,:);
roots = find(nodes(:,1) > 0);
assert(numel(roots) == 600 && size(nodes,2) == 7, 'Incomplete model file.');
if ischar(input) || isstring(input)
    assert(strcmp(read_header(input),header), 'Use an unmodified MATLAB inputs export.');
    table = dlmread(input,',',1,0);
    out.end_h = table(:,1);
    assert(all(isfinite(out.end_h)) && all(diff(out.end_h)>0), 'Expected one chronological trip.');
    X = table(:,2:end);
else
    out.end_h = [];
    X = input;
end
assert(isnumeric(X) && isreal(X) && ismatrix(X) && size(X,2)==20 && size(X,1)>0 ...
    && ~any(isinf(X(:))), 'Expected N by 20 features. Missing values must be NaN.');
n = size(X,1);
logits = repmat(params(1:4),n,1);
for k = 1:numel(roots)
    root = roots(k);
    cls = nodes(root,1);
    at = repmat(root,n,1);
    active = find(nodes(at,2)>0);
    while ~isempty(active)
        branch = nodes(at(active),:);
        value = X(active + (branch(:,2)-1)*n);
        left = value <= branch(:,3) | (isnan(value) & branch(:,4)==1);
        next = branch(:,6);
        next(left) = branch(left,5);
        assert(all(next > at(active)) && all(next <= size(nodes,1)), 'Invalid tree.');
        at(active) = next;
        active = find(nodes(at,2)>0);
    end
    logits(:,cls) = logits(:,cls) + nodes(at,7);
end
p = exp(logits - max(logits,[],2));
out.probabilities = p ./ sum(p,2);
out.score = 1 - out.probabilities(:,1);
out.limit = params(5);
out.flagged = out.score > out.limit;
out.pattern = 'No change alert';
out.alternative = '';
if any(out.flagged)
    names = {'less NOx removed','sensor drift','sensor stuck'};
    mass = sum(out.probabilities(out.flagged,2:4),1);
    [~,order] = sort(mass,'ascend');
    out.pattern = names{order(end)};
    if mass(order(end)) < params(6)*sum(mass)
        out.alternative = names{order(end-1)};
    end
end
end

function header = read_header(file)
fid = fopen(file,'rt');
assert(fid >= 0,'Cannot open CSV.');
cleanup = onCleanup(@() fclose(fid));
header = fgetl(fid);
end
