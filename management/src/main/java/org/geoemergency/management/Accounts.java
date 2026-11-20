package org.geoemergency.management;
import jakarta.servlet.http.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
@Service
public class Accounts {
    static final String SESSION="geoinsight_session", DEVICE="geoemercency_device";
    final JdbcTemplate db;
    Accounts(JdbcTemplate db){this.db=db;}
    static ResponseStatusException fail(int status,String message){return new ResponseStatusException(HttpStatusCode.valueOf(status),message);}
    static String digest(String value){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}catch(GeneralSecurityException e){throw new IllegalStateException(e);}}
    static String random(){byte[] bytes=new byte[32];new SecureRandom().nextBytes(bytes);return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);}
    static String password(String value,String salt){try{return salt+":"+HexFormat.of().formatHex(SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(new PBEKeySpec(value.toCharArray(),salt.getBytes(StandardCharsets.UTF_8),600000,256)).getEncoded());}catch(GeneralSecurityException e){throw new IllegalStateException(e);}}
    static boolean verify(String value,String encoded){if(encoded==null||!encoded.contains(":"))return false;return MessageDigest.isEqual(password(value,encoded.split(":",2)[0]).getBytes(StandardCharsets.UTF_8),encoded.getBytes(StandardCharsets.UTF_8));}
    static String cookie(HttpServletRequest request,String name){if(request.getCookies()!=null)for(Cookie c:request.getCookies())if(name.equals(c.getName()))return c.getValue();return "";}
    void cookie(HttpServletRequest request,HttpServletResponse response,String name,String value,long age){response.addHeader(HttpHeaders.SET_COOKIE,ResponseCookie.from(name,value).path("/api/agent").httpOnly(true).sameSite("Strict").secure(request.isSecure()).maxAge(age).build().toString());}
    Map<String,Object> current(HttpServletRequest request){String token=cookie(request,SESSION);if(token.isEmpty())return null;var rows=db.queryForList("SELECT u.* FROM user_accounts u JOIN user_logins l ON l.user_id=u.id WHERE l.token_hash=?",digest(token));return rows.isEmpty()?null:rows.getFirst();}
    long owner(HttpServletRequest request){var user=current(request);if(user==null)throw fail(401,"请先进入平台或登录用户账号");return ((Number)user.get("id")).longValue();}
    void login(long id,HttpServletRequest request,HttpServletResponse response){String token=random();db.update("INSERT INTO user_logins(token_hash,user_id) VALUES (?,?)",digest(token),id);cookie(request,response,SESSION,token,315360000);}
    Map<String,Object> ensure(HttpServletRequest request,HttpServletResponse response){var user=current(request);if(user!=null)return user;String device=cookie(request,DEVICE);var rows=device.isEmpty()?List.<Map<String,Object>>of():db.queryForList("SELECT * FROM user_accounts WHERE device_hash=? AND username IS NULL",digest(device));if(!rows.isEmpty())user=rows.getFirst();else{device=random();Long id=db.queryForObject("INSERT INTO user_accounts(device_hash) VALUES (?) RETURNING id",Long.class,digest(device));user=new HashMap<>();user.put("id",id);user.put("username",null);cookie(request,response,DEVICE,device,315360000);}login(((Number)user.get("id")).longValue(),request,response);return user;}
}
