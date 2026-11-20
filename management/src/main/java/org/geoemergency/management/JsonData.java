package org.geoemergency.management;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.*;
import org.springframework.stereotype.Component;
@Component
class JsonData {
    final ObjectMapper mapper;
    JsonData(ObjectMapper mapper){this.mapper=mapper;}
    String encode(Object value){try{return mapper.writeValueAsString(value);}catch(Exception e){throw Accounts.fail(422,"JSON 参数无效");}}
    Map<String,Object> object(Object value){if(value==null)return new LinkedHashMap<>();try{return mapper.readValue(value.toString(),new TypeReference<LinkedHashMap<String,Object>>(){});}catch(Exception e){throw new IllegalStateException("Stored JSON is invalid",e);}}
    Map<String,Object> row(Map<String,Object> row,String... fields){var result=new LinkedHashMap<>(row);for(String field:fields)result.put(field,object(row.get(field)));for(var entry:result.entrySet())if(entry.getValue() instanceof java.sql.Timestamp t)entry.setValue(t.toInstant().toString());return result;}
}
