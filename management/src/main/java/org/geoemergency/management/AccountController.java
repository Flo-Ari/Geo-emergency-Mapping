package org.geoemergency.management;
import jakarta.servlet.http.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
@RestController
@RequestMapping("/api/agent")
public class AccountController {
    final Accounts accounts;
    AccountController(Accounts accounts){this.accounts=accounts;}
    record Credentials(@NotNull @Size(min=3,max=80) @Pattern(regexp="^[A-Za-z0-9_\\-\\u4e00-\\u9fff]+$") String username,@NotNull @Size(min=8,max=200) String password){}
    @PostMapping("/account/register") @ResponseStatus(org.springframework.http.HttpStatus.CREATED) @Transactional
    public Object register(@Valid @RequestBody Credentials body,HttpServletRequest request,HttpServletResponse response){
        var user=accounts.ensure(request,response);if(user.get("username")!=null)throw Accounts.fail(409,"当前已登录注册账号");
        accounts.db.execute("SELECT pg_advisory_xact_lock(7642082)");
        if(!accounts.db.queryForList("SELECT id FROM user_accounts WHERE username=?",body.username()).isEmpty())throw Accounts.fail(409,"用户名已存在");
        String hash=Accounts.password(body.password(),Accounts.random().substring(0,32));
        accounts.db.update("UPDATE user_accounts SET username=?,password_hash=? WHERE id=?",body.username(),hash,user.get("id"));
        return Map.of("id",user.get("id"),"username",body.username());
    }
    @PostMapping("/account/login") @Transactional
    public Object login(@Valid @RequestBody Credentials body,HttpServletRequest request,HttpServletResponse response){
        var rows=accounts.db.queryForList("SELECT * FROM user_accounts WHERE username=?",body.username());
        if(rows.isEmpty()||!Accounts.verify(body.password(),(String)rows.getFirst().get("password_hash")))throw Accounts.fail(401,"用户名或密码不正确");
        var user=rows.getFirst();String old=Accounts.cookie(request,Accounts.SESSION);if(!old.isEmpty())accounts.db.update("DELETE FROM user_logins WHERE token_hash=?",Accounts.digest(old));
        accounts.login(((Number)user.get("id")).longValue(),request,response);return Map.of("id",user.get("id"),"username",user.get("username"));
    }
    @PostMapping("/logout") @Transactional
    public Object logout(HttpServletRequest request,HttpServletResponse response){String token=Accounts.cookie(request,Accounts.SESSION);if(!token.isEmpty())accounts.db.update("DELETE FROM user_logins WHERE token_hash=?",Accounts.digest(token));accounts.cookie(request,response,Accounts.SESSION,"",0);return Map.of("ok",true);}
}
