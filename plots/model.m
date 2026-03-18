% Analytic BB84 QKD Throughput Model
% Corrected MATLAB / Octave Compatible Version

clear
clc

global pulseRate dutyCycle mpn fiberLength fiberLoss rxLoss residPhase strayPh
global detEff0 detEff1 detLeak0 detLeak1 pDark0 pDark1 pAfter0 pAfter1
global blockSize nEdacSets estType confidence siftType eveChan

pulseRate = 5e6;
dutyCycle = 0.8;
mpn = 0.1;

fiberLength = 10.55;
fiberLoss = 0.237;
rxLoss = 10.4;

residPhase = 3*pi/180;

detEff0 = 0.117;
detEff1 = detEff0;

detLeak0 = 0.009;
detLeak1 = detLeak0;

pDark0 = 2.8e-5;
pDark1 = pDark0;

pAfter0 = 0.001;
pAfter1 = pAfter0;

strayPh = 0;

blockSize = 4096;
nEdacSets = 64;

estType = 'Bennett';
confidence = 1e-6;
siftType = 'BB84';

eveChan = 0;

rate = distilledRate;

fprintf('Final secret key rate = %.2f bits/sec\n',rate)

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function r = sourceRate
global pulseRate dutyCycle
r = pulseRate*dutyCycle;
end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function p = probOr(varargin)

p = 1;

for i = 1:nargin
    p = p*(1-varargin{i});
end

p = 1-p;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function [rate,qber] = siftedRate

global mpn fiberLength fiberLoss rxLoss residPhase strayPh
global detEff0 detEff1 detLeak0 detLeak1 pDark0 pDark1 pAfter0 pAfter1

pDark = (pDark0+pDark1)/2;

pDark = probOr(pDark,1-exp(-strayPh*(detEff0+detEff1)/2*.1^(0.1*rxLoss)));

e = (detEff0*detLeak0 + detEff1*detLeak1)/(detEff0+detEff1);

atten = .1^(0.1*(fiberLength*fiberLoss + rxLoss));

c = (detEff0+detEff1)/2 * mpn * atten /(1+detLeak0+detLeak1);

pwDetect = probOr(pDark,1-exp(-c*(e+0.5)));

pAfter = pwDetect*(pAfter0+pAfter1)/2;

pwDetect = probOr(pwDetect,pAfter);

pmCorr = probOr(pDark,pAfter,1-exp(-c*(e+cos(residPhase/2)^2)));

pmIncorr = probOr(pDark,pAfter,1-exp(-c*(e+sin(residPhase/2)^2)));

pmValid = probOr(pmCorr,pmIncorr);

if pmValid == 0
    rate = 0;
    qber = 0;
    return
end

rate = pmValid/2 * sourceRate;

qber = (pmIncorr - pmCorr*pmIncorr)/pmValid;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function ovhd = EDACoverhead(qber)

global nEdacSets blockSize

qber = max(qber,1e-12);

ovhd = qber*(1-log2(qber)) + nEdacSets/blockSize;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function est = entropyEstimate(qber)

global estType blockSize confidence

b = blockSize;
e = qber*b;

switch estType

case 'Bennett'
est = bennett(b,e,confidence);

case 'Slutsky'
est = slutsky(b,e,confidence);

case 'Myers'
est = myers(b,e,confidence);

otherwise
error('Unknown entropy estimator')

end

est = est/blockSize;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function est = bennett(b,e,confidence)

t = 2.828427*e;

dev2 = 6.828427*e;

conf1 = sqrt(2)*erfinv(1-confidence);

est = b - e - t - conf1*sqrt(dev2);

est = est + 2*log2(confidence);

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function est = slutsky(b,e,confidence)

conf1 = erfinv(1-confidence);

eprime = min(e/b + conf1/sqrt(2*b),1/3);

t = (1-3*eprime)/(1-eprime);

t = (1+1.442695*log(1-0.5*t*t))*(b-e);

dev2 = (b-e)/2;

est = b - e - t - conf1*sqrt(dev2);

est = est + 2*log2(confidence);

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function mpdisc = estimatePNSbits(sift)

global mpn

p0 = exp(-mpn);
p1 = p0*mpn;
p2x = 1-p0-p1;

m = p2x/(p1+p2x);

mpdisc = m*sift;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function rate = distilledRate

global confidence

[sift,qber] = siftedRate;

ovhd = EDACoverhead(qber);

ent = entropyEstimate(qber);

mpd = estimatePNSbits(sift);

mpd = mpd + sqrt(2)*erfinv(1-confidence)*sqrt(mpd*(1-mpd/sift));

rate = max(sift*(ent-ovhd) - mpd,0);

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function entropy = myers(n,k,confidence)

global myers_n myers_k myers_confidence myers_pe

p = 1 - InvBetaApprox(n-k,k,confidence);

myers_n = n;
myers_k = k;
myers_confidence = confidence;

p = fzero(@myers_binomtail,p);

p = min(p,1/3);

myers_pe = .5 + sqrt(p/(1-p)*(1 - p/(1-p)));

r = fminbnd(@myers_neg_renyi_entropy,1.01,2);

entropy = -myers_neg_renyi_entropy(r);

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function s = myers_binomtail(p)

global myers_n myers_k myers_confidence

s = 0;

for i = 0:myers_k
    s = s + nchoosek(myers_n,i)*p^i*(1-p)^(myers_n-i);
end

s = s - myers_confidence;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function h = myers_neg_renyi_entropy(r)

global myers_n myers_k myers_confidence myers_pe

h = (myers_n-myers_k)/(1-r)*log2(myers_pe^r + (1-myers_pe)^r);

t = log2(r/((r-1)*myers_confidence));

h = h - log2(myers_n+t+1);

h = h - log2(r/myers_confidence)/(r-1) - t - 2;

h = -h;

end

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

function v = InvBetaApprox(a,b,p)

y = sqrt(2)*erfinv(1-2*p);

l = y*y/6 - .5;

a1 = 1/(2*a-1);
b1 = 1/(2*b-1);

h = 2/(a1+b1);

w = y*sqrt(h+l)/h - (b1-a1)*(l+5/6-2/(3*h));

v = a/(a+b*exp(2*w));

end