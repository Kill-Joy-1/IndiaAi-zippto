-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank,
       city,
       round(sum(gmv - refund_amount), 2) AS net_gmv_inr
FROM order_margin WHERE since_launch
GROUP BY city ORDER BY rank;
