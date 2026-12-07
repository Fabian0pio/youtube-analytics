--analiza pobranych danych
SELECT 
    c.title AS channel,
    CASE 
        WHEN v.duration_seconds <= 60 THEN 'Shorts'
        ELSE 'Long'
    END AS format,
    COUNT(*) AS video_count,
    ROUND(AVG(v.views), 0) AS avg_views,
    ROUND(AVG((v.likes + v.comments) * 100.0 / v.views), 2) AS engagement_rate
FROM videos AS v
INNER JOIN channels AS c
    ON v.channel_id = c.channel_id
WHERE v.duration_seconds > 0 
  AND v.views > 0
GROUP BY c.title, format
ORDER BY c.title ASC, avg_views DESC;
-- 3 najlepsze filmy
with ranked_videos as (
    select c.title as channel, 
    v.title as video_title,
    v.views as views,
    round((v.likes + v.comments) * 100.0 / v.views, 2) as engagment_rate,
    row_number() over (partition by c.channel_id order by v.views desc) as rn
    from videos as v 
    inner join channels as c
    on v.channel_id = c.channel_id
    where v.views > 0
)
select channel, rn as rank, video_title, views, engagment_rate
from ranked_videos
where rn <= 3 
order by channel asc, rn asc;

--skala kanalu vs nowe wyniki
select 
c.title as channel,
c.subscribers,
round(avg(v.views), 0) as avg_recent_views,
round(avg(v.views) * 100.0 / c.subscribers, 2) as views_to_subs_pct,
round(sum(v.views) * 100.0 / c.views, 2) as recent_50_share_pct
from channels as c
inner join videos as v
on c.channel_id = v.channel_id
where
v.duration_seconds > 0 and c.subscribers > 0 and c.views > 0
group by 
c.channel_id,
c.title,
c.subscribers,
c.views
order by 
views_to_subs_pct desc;
