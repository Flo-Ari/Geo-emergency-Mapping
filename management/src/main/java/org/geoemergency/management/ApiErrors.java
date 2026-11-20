package org.geoemergency.management;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.dao.DataAccessException;
@RestControllerAdvice
public class ApiErrors {
    static ResponseEntity<?> response(int status,String code,String message) {
        return ResponseEntity.status(status).body(Map.of("error",Map.of("code",code,"message",message,"request_id",UUID.randomUUID().toString())));
    }
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<?> request(ResponseStatusException e) { return response(e.getStatusCode().value(),"request_error",e.getReason()==null?"请求无效":e.getReason()); }
    @ExceptionHandler({MethodArgumentNotValidException.class,HttpMessageNotReadableException.class,org.springframework.web.method.annotation.MethodArgumentTypeMismatchException.class})
    ResponseEntity<?> validation(Exception e) {return response(422,"validation_error","参数格式或取值无效");}
    @ExceptionHandler(DataAccessException.class)
    ResponseEntity<?> database(DataAccessException e) {return response(503,"database_unavailable","数据库暂不可用，请稍后重试");}
    @ExceptionHandler(Exception.class)
    ResponseEntity<?> unexpected(Exception e) {return response(500,"internal_error","服务异常，请稍后重试");}
}
