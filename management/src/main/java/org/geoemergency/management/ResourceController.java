package org.geoemergency.management;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/external")
public class ResourceController {
    final JdbcTemplate db;final JsonData json;
    ResourceController(JdbcTemplate db,JsonData json){this.db=db;this.json=json;}
    static final String COLUMNS="id,name,importer,resource_type,origin,content,category,location,meta,layer_id,discovered_at,imported_at";
    @GetMapping("/resources") public Object resources(@RequestParam(required=false) Long before,@RequestParam(defaultValue="20") int limit){return page("origin IN ('external','demo')",new ArrayList<>(),"imported_at",before,limit);}
    @GetMapping("/live") public Object live(@RequestParam String bbox,@RequestParam(required=false) Long before,@RequestParam(defaultValue="20") int limit){double[] b=bounds(bbox);var args=new ArrayList<Object>();args.add(b[1]);args.add(b[3]);args.add(b[0]);args.add(b[2]);String lng="CAST(location->>'longitude' AS double precision)";String predicate=b[0]<=b[2]?lng+" BETWEEN ? AND ?":"("+lng+">=? OR "+lng+"<=?)";return page("resource_type='text' AND origin<>'news' AND CAST(location->>'latitude' AS double precision) BETWEEN ? AND ? AND "+predicate,args,"discovered_at",before,limit);}
    static double[] bounds(String value){try{String[] parts=value.split(",",-1);if(parts.length!=4)throw new IllegalArgumentException();double[] b=Arrays.stream(parts).mapToDouble(Double::parseDouble).toArray();if(Arrays.stream(b).anyMatch(v->!Double.isFinite(v))||Math.abs(b[0])>180||Math.abs(b[2])>180||Math.abs(b[1])>90||Math.abs(b[3])>90||b[1]>=b[3]||b[0]==b[2])throw new IllegalArgumentException();return b;}catch(IllegalArgumentException e){throw Accounts.fail(422,"bbox 范围无效");}}
    Object page(String where,List<Object> args,String time,Long before,int limit){if(limit<1||limit>50)throw Accounts.fail(422,"limit 必须在 1 到 50 之间");if(before!=null){var anchors=db.queryForList("SELECT "+time+" FROM external_resources WHERE id=?",before);if(!anchors.isEmpty()){where+=" AND ("+time+"<? OR ("+time+"=? AND id<?))";args.add(anchors.getFirst().get(time));args.add(anchors.getFirst().get(time));args.add(before);}}args.add(limit+1);var rows=db.queryForList("SELECT "+COLUMNS+" FROM external_resources WHERE "+where+" ORDER BY "+time+" DESC,id DESC LIMIT ?",args.toArray());var out=new LinkedHashMap<String,Object>();out.put("items",rows.stream().limit(limit).map(r->json.row(r,"location","meta")).toList());out.put("next",rows.size()>limit?rows.get(limit-1).get("id"):null);return out;}
    @GetMapping("/management-health") public Object health(){db.queryForObject("SELECT 1",Integer.class);return Map.of("status","ok","service","spring-boot-management");}
}
