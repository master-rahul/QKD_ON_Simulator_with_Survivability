clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

list_file = ["NP_RFR_FF", "NP_LAR_FF","DPP_RFR_FF", "DPP_LAR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];

num_algo = length(list_file);

colors = [
    0.0000 0.4470 0.7410;
    0.8500 0.3250 0.0980;
    0.9290 0.6940 0.1250;
    0.4940 0.1840 0.5560;
    0.4660 0.6740 0.1880;
    0.2660 0.4740 0.1880;
];

data0 = readtable(sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', list_file(1)));
traffic_load = data0.traffic_load;
num_loads = length(traffic_load);

success_mat  = zeros(num_loads, num_algo);
blocking_mat = zeros(num_loads, num_algo);
blocking_mat_percent = zeros(num_loads, num_algo);

for i = 1:num_algo
    
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', list_file(i));
    data = readtable(file_path);

    allocated = data.allocated;
    blocked   = data.blocked;
    total_req = allocated + blocked;

    % Success & Blocking ratios
    success_mat(:,i)  = allocated ./ total_req;
    blocking_mat(:,i) = blocked   ./ total_req;

    % Blocking in percentage
    blocking_mat_percent(:,i) = (blocked ./ total_req) * 100;

    % ---- Average Blocking (All Traffic) ----
    avg_block_all = mean(blocking_mat_percent(:,i));

    % ---- Average Blocking (Traffic Load > 50) ----
    idx = traffic_load > 40;
    avg_block_after40 = mean(blocking_mat_percent(idx,i));

    idx1 = traffic_load > 60;
    avg_block_after60 = mean(blocking_mat_percent(idx1,i));
    
    idx2 = traffic_load > 80;
    avg_block_after80 = mean(blocking_mat_percent(idx2,i));

    fprintf('%s -> Avg Blocking (All): %.2f%% | After 40: %.2f%% | After 60: %.2f%% | After 80: %.2f%%\n', ...
        list_file(i), avg_block_all, avg_block_after40, avg_block_after60, avg_block_after80);
end

b2 = bar(traffic_load, blocking_mat, 'grouped');

for i = 1:num_algo
    b2(i).FaceColor = colors(i,:);
end

xlabel('Traffic Load');
ylabel('Blocking Rate');
title('Traffic Load vs Blocking Rate');
ylim([0 1.05]);

legend(list_file, 'Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'blocking_probability.pdf','-dpdf','-r300');