package org.geoemergency.management;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.nio.file.*;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.*;
import org.springframework.http.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/agent/platform")
public class TaskController {
    final Accounts users;final JsonData json;final Path root;final Map<String,Object> actions;
    TaskController(Accounts users,JsonData json,@Value("${management.files}") String root)throws java.io.IOException{this.users=users;this.json=json;this.root=Path.of(root);try(var stream=new ClassPathResource("actions.json").getInputStream()){actions=json.object(new String(stream.readAllBytes(),java.nio.charset.StandardCharsets.UTF_8));}}
    record Command(@NotNull String action,Map<String,Object> arguments){}
    record Completion(@NotNull @Pattern(regexp="completed|failed") String status,Map<String,Object> result){}
    Map<String,Object> owned(long id,long user,boolean lock){var rows=users.db.queryForList("SELECT id,action,arguments,status,result,created_at FROM platform_tasks WHERE id=? AND user_id=?"+(lock?" FOR UPDATE":""),id,user);if(rows.isEmpty())throw Accounts.fail(404,"任务不存在");return json.row(rows.getFirst(),"arguments","result");}
    @GetMapping("/actions") public Object actions(){return actions;}
    @PostMapping("/commands") @ResponseStatus(HttpStatus.CREATED) @Transactional
    public Object create(@Valid @RequestBody Command body,HttpServletRequest request){long user=users.owner(request);if(!actions.containsKey(body.action()))throw Accounts.fail(422,"未知浏览器工具");String args=json.encode(body.arguments()==null?Map.of():body.arguments());if(args.length()>2_000_000)throw Accounts.fail(413,"工具参数过大");Long id=users.db.queryForObject("INSERT INTO platform_tasks(user_id,action,arguments,status,result) VALUES (?,?,CAST(? AS jsonb),'pending','{}'::jsonb) RETURNING id",Long.class,user,body.action(),args);return owned(id,user,false);}
    @GetMapping("/commands") public Object pending(HttpServletRequest request){long user=users.owner(request);return users.db.queryForList("SELECT id,action,arguments,status,result,created_at FROM platform_tasks WHERE user_id=? AND status='pending' ORDER BY id LIMIT 8",user).stream().map(r->json.row(r,"arguments","result")).toList();}
    @GetMapping("/commands/{id}") public Object get(@PathVariable long id,HttpServletRequest request){return owned(id,users.owner(request),false);}
    @PostMapping("/commands/{id}/claim") @Transactional
    public Object claim(@PathVariable long id,HttpServletRequest request){long user=users.owner(request);owned(id,user,false);if(users.db.update("UPDATE platform_tasks SET status='running' WHERE id=? AND user_id=? AND status='pending'",id,user)!=1)throw Accounts.fail(409,"任务已由其他页面领取");return owned(id,user,false);}
    static byte[] png(String image){try{if(image.length()>20_000_000||!image.startsWith("data:image/png;base64,"))throw new IllegalArgumentException();byte[] data=Base64.getDecoder().decode(image.substring(22));if(data.length<8||!Arrays.equals(Arrays.copyOf(data,8),new byte[]{(byte)137,80,78,71,13,10,26,10}))throw new IllegalArgumentException();return data;}catch(IllegalArgumentException e){throw Accounts.fail(422,"专题图图像无效");}}
    @PostMapping("/commands/{id}/complete") @Transactional
    public Object complete(@PathVariable long id,@Valid @RequestBody Completion body,HttpServletRequest request)throws java.io.IOException{
        long user=users.owner(request);var row=owned(id,user,true);if(!"running".equals(row.get("status")))throw Accounts.fail(409,"任务未在运行或已完成");
        var result=new LinkedHashMap<String,Object>(body.result()==null?Map.of():body.result());Object image=result.remove("image_data");
        if(image!=null){if(!(image instanceof String))throw Accounts.fail(422,"专题图图像无效");byte[] data=png((String)image);Path folder=root.resolve(Long.toString(user)).resolve("thematics");Files.createDirectories(folder);Path temp=Files.createTempFile(folder,".artifact-",".png");try{Files.write(temp,data);Files.move(temp,folder.resolve(id+".png"),StandardCopyOption.REPLACE_EXISTING,StandardCopyOption.ATOMIC_MOVE);}finally{Files.deleteIfExists(temp);}String title=String.valueOf(result.getOrDefault("title","专题图"));result.put("artifact",Map.of("id",id,"title",title.substring(0,Math.min(title.length(),200)),"url","/api/agent/platform/artifacts/"+id,"thumbnail","/api/agent/platform/artifacts/"+id));}
        users.db.update("UPDATE platform_tasks SET status=?,result=CAST(? AS jsonb) WHERE id=? AND user_id=?",body.status(),json.encode(result),id,user);return owned(id,user,false);
    }
    @GetMapping("/artifacts/{id}") public ResponseEntity<Resource> artifact(@PathVariable long id,HttpServletRequest request){long user=users.owner(request);var row=owned(id,user,false);Path file=root.resolve(Long.toString(user)).resolve("thematics").resolve(id+".png");if(!"completed".equals(row.get("status"))||!Files.isRegularFile(file))throw Accounts.fail(404,"专题图成果不存在");return ResponseEntity.ok().contentType(MediaType.IMAGE_PNG).header(HttpHeaders.CONTENT_DISPOSITION,"inline; filename=\"thematic-"+id+".png\"").body(new FileSystemResource(file));}
}
